"""Shared public metadata; every caller authorizes its project before using this port."""

import hashlib
import json
import math
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from smartregression.adapters.storage.connection import database_transaction
from smartregression.adapters.storage.project_store import BoundProjectStore
from smartregression.application.auth import AuthFailure
from smartregression.contracts.repository import RepositoryOverview
from smartregression.contracts.repository_sync import MetadataCheck, RepositorySyncStatus


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(encoded(value).encode()).hexdigest()


def key(url):
    return url.lower()


class PostgresRepositorySyncStore:
    def __init__(self, engine):
        self.engine = engine

    def read_state(self, owner, project, commit):
        from smartregression.adapters.storage.repository_job_store import view
        from smartregression.core.explorer.graph import PARSER_CONFIG

        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            prepared = tx.execute(
                "SELECT commit FROM smartregression.web_explorer_snapshots WHERE "
                "owner_id=:owner AND project_id=:project AND commit=:commit AND config_dige"
                "st=:config",
                owner=owner,
                project=project,
                commit=commit,
                config=PARSER_CONFIG,
            ).scalar_one_or_none()
            row = (
                tx.execute(
                    "SELECT * FROM smartregression.web_repository_jobs WHERE owner_id=:owner "
                    "AND project_id=:project AND commit=:commit AND operation='index' "
                    "ORDER BY created_at DESC,id DESC LIMIT 1",
                    owner=owner,
                    project=project,
                    commit=commit,
                )
                .mappings()
                .first()
            )
            return prepared, view(row) if row else None

    def payload(self, url):
        with database_transaction(self.engine) as conn:
            row = (
                conn.execute(
                    __import__("sqlalchemy").text(
                        "SELECT payload,payload_digest FROM smartregression.web_repository_"
                        "metadata "
                        "WHERE repository_url=:url"
                    ),
                    {"url": key(url)},
                )
                .mappings()
                .first()
            )
            if row is None or row["payload"] is None:
                return None
            if digest(row["payload"]) != row["payload_digest"]:
                raise AuthFailure("repository_metadata_integrity", 503)
            return row["payload"]

    def status(self, url):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            row = (
                tx.execute(
                    "SELECT * FROM smartregression.web_repository_metadata WHERE repository"
                    "_url=:url",
                    url=key(url),
                )
                .mappings()
                .first()
            )
            check = (
                tx.execute(
                    "SELECT * FROM smartregression.web_repository_sync_checks WHERE reposit"
                    "ory_url=:url "
                    "ORDER BY created_at DESC,id DESC LIMIT 1",
                    url=key(url),
                )
                .mappings()
                .first()
            )
        value = RepositorySyncStatus()
        if row:
            if row["payload"] is not None:
                if digest(row["payload"]) != row["payload_digest"]:
                    raise AuthFailure("repository_metadata_integrity", 503)
                value.repository = RepositoryOverview.model_validate(row["payload"]["overview"])
                value.cache_status = (
                    "fresh"
                    if (
                        row["last_success_at"]
                        and (datetime.now(UTC) - row["last_success_at"]).total_seconds() < 300
                    )
                    else "stale"
                )
            for name in ("last_checked_at", "last_success_at", "next_check_at", "error_code"):
                setattr(value, name, row[name])
        if check:
            value.check = MetadataCheck.model_validate(
                {n: check[n] for n in MetadataCheck.model_fields}
            )
        return value

    @staticmethod
    def recover(tx):
        # An archived/deleted project's queued poll must not occupy the shared
        # repository slot forever. Never interrupt a poll already in flight.
        tx.execute(
            "UPDATE smartregression.web_repository_sync_checks c SET status='failed',"
            "error_code='repository_sync_paused',finished_at=now() WHERE "
            "c.status='queued' AND c.automatic AND NOT EXISTS "
            "(SELECT 1 FROM smartregression.web_projects p "
            "JOIN smartregression.web_users u ON u.id=p.owner_id WHERE "
            "lower(p.repository_url)=c.repository_url AND NOT p.archived AND NOT p.deleted "
            "AND u.enabled AND u.verified)"
        )
        tx.execute(
            "WITH expired AS (UPDATE smartregression.web_repository_sync_checks SET "
            "status='failed',error_code='repository_metadata_interrupted',"
            "finished_at=now(),lease=NULL,lease_until=NULL WHERE status='running' "
            "AND lease_until<now() RETURNING repository_url) "
            "UPDATE smartregression.web_repository_metadata SET next_check_at=now(),"
            "error_code='repository_metadata_interrupted' WHERE repository_url IN "
            "(SELECT repository_url FROM expired)"
        )

    def enqueue(self, url, *, automatic=False):
        url = key(url)
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.execute("SELECT pg_advisory_xact_lock(742041)")
            self.recover(tx)
            tx.execute(
                "INSERT INTO smartregression.web_repository_metadata(repository_url) "
                "VALUES(:url) ON CONFLICT DO NOTHING",
                url=url,
            )
            existing = (
                tx.execute(
                    "SELECT * FROM smartregression.web_repository_sync_checks WHERE reposit"
                    "ory_url=:url "
                    "AND (status IN ('queued','running') OR created_at>now()-interval '60 s"
                    "econds') "
                    "ORDER BY created_at DESC,id DESC LIMIT 1",
                    url=url,
                )
                .mappings()
                .first()
            )
            if existing:
                return dict(existing), False
            row = (
                tx.execute(
                    "INSERT INTO smartregression.web_repository_sync_checks"
                    "(id,repository_url,status,automatic) VALUES(:id,:url,'queued',:automat"
                    "ic) RETURNING *",
                    id=str(uuid4()),
                    url=url,
                    automatic=automatic,
                )
                .mappings()
                .one()
            )
            return dict(row), True

    def due(self, limit=20):
        with database_transaction(self.engine) as conn:
            return list(
                conn.execute(
                    __import__("sqlalchemy").text(
                        "SELECT lower(p.repository_url) AS url FROM smartregressio"
                        "n.web_projects p "
                        "JOIN smartregression.web_users u ON u.id=p.owner_id "
                        "LEFT JOIN smartregression.web_repository_metadata m ON "
                        "m.repository_url=lower(p.repository_url) WHERE NOT p.archived AND "
                        "NOT p.deleted "
                        "AND u.enabled AND u.verified AND (m.next_check_at IS NULL OR m.nex"
                        "t_check_at<=now()) "
                        "AND NOT EXISTS (SELECT 1 FROM "
                        "smartregression.web_repository_sync_checks c "
                        "WHERE c.repository_url=lower(p.repository_url) "
                        "AND c.status IN ('queued','running')) "
                        "GROUP BY lower(p.repository_url) "
                        "ORDER BY min(m.next_check_at) NULLS FIRST,url LIMIT :limit"
                    ),
                    {"limit": limit},
                ).scalars()
            )

    def claim(self, identity=None):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.execute("SELECT pg_advisory_xact_lock(742041)")
            self.recover(tx)
            if (
                tx.execute(
                    "SELECT count(*) FROM smartregression.web_repository_sync_checks "
                    "WHERE status='running'"
                ).scalar_one()
                >= 2
            ):
                return None
            row = (
                tx.execute(
                    "SELECT c.* FROM smartregression.web_repository_sync_checks c "
                    "WHERE c.status='queued' "
                    + ("AND c.id=:id " if identity else "")
                    + "AND (NOT c.automatic OR EXISTS "
                    "(SELECT 1 FROM smartregression.web_projects p "
                    "JOIN smartregression.web_users u ON u.id=p.owner_id WHERE "
                    "lower(p.repository_url)=c.repository_url AND NOT p.archived AND NOT p.deleted "
                    "AND u.verified AND u.enabled)) "
                    "ORDER BY c.created_at,c.id FOR UPDATE OF c SKIP LOCKED LIMIT 1",
                    id=identity,
                )
                .mappings()
                .first()
            )
            if row is None:
                return None
            lease = str(uuid4())
            tx.execute(
                "UPDATE smartregression.web_repository_sync_checks SET status='running',lea"
                "se=:lease,"
                "lease_until=now()+interval '90 seconds' WHERE id=:id",
                lease=lease,
                id=row["id"],
            )
            return {**dict(row), "lease": lease}

    def heartbeat(self, job):
        with database_transaction(self.engine) as conn:
            row = (
                BoundProjectStore(conn)
                .execute(
                    "UPDATE smartregression.web_repository_sync_checks SET "
                    "lease_until=now()+interval '90 seconds' WHERE id=:id AND lease=:lease "
                    "AND status='running' RETURNING id",
                    id=job["id"],
                    lease=job["lease"],
                )
                .first()
            )
            if not row:
                raise AuthFailure("repository_metadata_lease_lost", 409)

    def finish(self, job, payload=None, error=None, retry_at=None):
        now = datetime.now(UTC)
        jitter = int(hashlib.sha256(job["repository_url"].encode()).hexdigest()[:4], 16) % 61
        next_check = max(now + timedelta(seconds=600 + jitter), retry_at or now)
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.execute("SELECT pg_advisory_xact_lock(742041)")
            changed = tx.execute(
                "UPDATE smartregression.web_repository_sync_checks SET status=:status,error"
                "_code=:error,"
                "finished_at=now(),lease=NULL,lease_until=NULL WHERE id=:id AND lease=:lease "
                "AND status='running' RETURNING id",
                status="failed" if error else "completed",
                error=error,
                id=job["id"],
                lease=job["lease"],
            ).first()
            if not changed:
                return False
            if error:
                tx.execute(
                    "UPDATE smartregression.web_repository_metadata SET last_checked_at=now(),"
                    "next_check_at=:next,error_code=:error WHERE repository_url=:url",
                    url=job["repository_url"],
                    next=next_check,
                    error=error,
                )
            else:
                RepositoryOverview.model_validate(payload["overview"])
                tx.execute(
                    "UPDATE smartregression.web_repository_metadata SET payload=CAST(:paylo"
                    "ad AS jsonb),"
                    "payload_digest=:digest,last_checked_at=now(),last_success_at=now(),"
                    "next_check_at=:next,error_code=NULL WHERE repository_url=:url",
                    url=job["repository_url"],
                    payload=encoded(payload),
                    digest=digest(payload),
                    next=next_check,
                )
            return True


class PostgresGitHubGate:
    def __init__(self, engine, token=None):
        self.engine = engine
        self.bucket = hashlib.sha256(
            ("api.github.com:" + (token or "anonymous")).encode()
        ).hexdigest()

    def state(self):
        with database_transaction(self.engine) as conn:
            row = (
                BoundProjectStore(conn)
                .execute(
                    "SELECT * FROM smartregression.web_github_rate_limits WHERE bucket=:bucket",
                    bucket=self.bucket,
                )
                .mappings()
                .first()
            )
            state = dict(row) if row else {}
            if state.get("remaining") == 0 and state.get("reset_at"):
                state["blocked_until"] = max(
                    state.get("blocked_until") or state["reset_at"], state["reset_at"]
                )
            return state

    def heartbeat(self):
        with database_transaction(self.engine) as conn:
            BoundProjectStore(conn).execute(
                "INSERT INTO smartregression.web_github_rate_limits(bucket) VALUES(:bucket) "
                "ON CONFLICT(bucket) DO UPDATE SET updated_at=now()",
                bucket="worker:" + self.bucket,
            )

    def worker_alive(self):
        with database_transaction(self.engine) as conn:
            return bool(
                BoundProjectStore(conn)
                .execute(
                    "SELECT updated_at>now()-interval '120 seconds' FROM "
                    "smartregression.web_github_rate_limits WHERE bucket=:bucket",
                    bucket="worker:" + self.bucket,
                )
                .scalar_one_or_none()
            )

    @staticmethod
    def validate(row, *, automatic=False):
        now = datetime.now(UTC)
        if row.get("error_code") == "github_authentication_failed":
            raise ValueError("github_authentication_failed")
        blocked = row.get("blocked_until")
        if row.get("remaining") == 0:
            blocked = max(blocked or now, row.get("reset_at") or now + timedelta(seconds=60))
        if automatic and row.get("remaining") is not None and row["remaining"] <= 10:
            blocked = max(blocked or now, row.get("reset_at") or now + timedelta(seconds=60))
        if blocked and blocked > now:
            from smartregression.adapters.github_errors import RepositoryRateLimit

            raise RepositoryRateLimit(math.ceil((blocked - now).total_seconds()))

    def reserve(self, *, automatic=False):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.execute("SELECT pg_advisory_xact_lock(742042)")
            tx.execute(
                "INSERT INTO smartregression.web_github_rate_limits(bucket) "
                "VALUES(:bucket) ON CONFLICT DO NOTHING",
                bucket=self.bucket,
            )
            row = dict(
                tx.execute(
                    "SELECT * FROM smartregression.web_github_rate_limits WHERE bucket=:buc"
                    "ket FOR UPDATE",
                    bucket=self.bucket,
                )
                .mappings()
                .one()
            )
            if row.get("reset_at") and row["reset_at"] <= datetime.now(UTC):
                row["remaining"] = None
            self.validate(row, automatic=automatic)
            tx.execute(
                "UPDATE smartregression.web_github_rate_limits SET "
                "remaining=CASE WHEN remaining IS NULL OR reset_at<=now() "
                "THEN NULL ELSE greatest(remaining-1,0) END "
                "WHERE bucket=:bucket",
                bucket=self.bucket,
            )

    def observe(self, headers, error=None):
        def number(name):
            try:
                return max(0, int(headers.get(name)))
            except TypeError, ValueError, OverflowError:
                return None

        remaining, limit, reset = (
            number(n)
            for n in (
                "x-ratelimit-remaining",
                "x-ratelimit-limit",
                "x-ratelimit-reset",
            )
        )
        try:
            reset_at = datetime.fromtimestamp(reset, UTC) if reset else None
        except ValueError, OverflowError, OSError:
            reset_at = None
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.execute("SELECT pg_advisory_xact_lock(742042)")
            row = (
                tx.execute(
                    "SELECT * FROM smartregression.web_github_rate_limits WHERE bucket=:buc"
                    "ket FOR UPDATE",
                    bucket=self.bucket,
                )
                .mappings()
                .first()
            )
            if row is None:
                return
            failures = row["secondary_failures"]
            blocked = row["blocked_until"]
            code = str(error) if error else None
            if row["error_code"] == "github_authentication_failed":
                code = "github_authentication_failed"
            if code == "github_rate_limit":
                failures += 1
                delay = getattr(error, "retry_after", 60)
                if remaining != 0:
                    delay = max(delay, min(3600, 60 * 2 ** min(failures - 1, 6)))
                blocked = max(
                    blocked or datetime.now(UTC), datetime.now(UTC) + timedelta(seconds=delay)
                )
            elif remaining == 0 and reset_at:
                blocked = max(blocked or datetime.now(UTC), reset_at)
            elif error is None:
                failures = 0
            # Late responses cannot resurrect quota or shorten a confirmed cooldown.
            if reset_at and row["reset_at"] and reset_at < row["reset_at"]:
                remaining, limit, reset_at = None, None, None
            elif (
                remaining is not None
                and row["remaining"] is not None
                and reset_at == row["reset_at"]
            ):
                remaining = min(remaining, row["remaining"])
            tx.execute(
                "UPDATE smartregression.web_github_rate_limits SET remaining=COALESCE(:rema"
                "ining,remaining),"
                '"limit"=COALESCE(:limit,"limit"),reset_at=COALESCE(:reset,reset_at),'
                "blocked_until=:blocked,error_code=:error,secondary_failures=:failures,upda"
                "ted_at=now() "
                "WHERE bucket=:bucket",
                bucket=self.bucket,
                remaining=remaining,
                limit=limit,
                reset=reset_at,
                blocked=blocked,
                error=code,
                failures=failures,
            )
