"""Owned, fenced architecture jobs and immutable source/document/step records."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from smartregression.adapters.storage.connection import database_transaction
from smartregression.adapters.storage.project_store import BoundProjectStore
from smartregression.adapters.storage.repository_job_store import packed, signature
from smartregression.adapters.storage.work_admission import active_work
from smartregression.application.auth import AuthFailure
from smartregression.contracts.architecture_system import SystemDocument, SystemJob
from smartregression.core.architecture_system import ANALYZER_VERSION, PROFILE


def job_view(row):
    if row is None:
        raise AuthFailure("architecture_job_not_found", 404)
    return SystemJob(
        **{key: row[key] for key in SystemJob.model_fields if key != "created_at" and key in row},
        created_at=row["created_at"].isoformat(),
    )


class PostgresArchitectureStore:
    def __init__(self, engine):
        self.engine = engine

    def interrupt_abandoned(self):
        """Startup only, after the product backend's singleton lock is acquired."""
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.execute(
                "UPDATE smartregression.web_architecture_jobs SET status='interrupted',"
                "phase='Backend đã khởi động lại; dữ liệu đã đọc vẫn còn',"
                "lease=NULL,lease_until=NULL,updated_at=now() "
                "WHERE status IN ('queued','running')"
            )

    @staticmethod
    def recover(tx):
        tx.execute(
            "UPDATE smartregression.web_architecture_jobs SET status='interrupted',"
            "phase='Tác vụ bị gián đoạn; dữ liệu đã đọc vẫn được giữ',lease=NULL,lease_until=NULL "
            "WHERE status IN ('queued','running') AND "
            "COALESCE(lease_until,updated_at+interval '180 seconds')<now()"
        )

    def create(self, owner, project, sha, key, request):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.execute("SELECT pg_advisory_xact_lock(741031)")
            tx.lock_owner(owner)
            current = tx.get(owner, project, lock=True)
            self.recover(tx)
            digest = signature([PROFILE, current.repository_url, sha, request])
            old = (
                tx.execute(
                    "SELECT * FROM smartregression.web_architecture_jobs WHERE "
                    "owner_id=:owner AND project_id=:project AND idempotency_key=:key",
                    owner=owner,
                    project=project,
                    key=key,
                )
                .mappings()
                .first()
            )
            if old:
                if old["input_digest"] != digest:
                    raise AuthFailure("idempotency_conflict", 409)
                return job_view(old), False
            same = (
                tx.execute(
                    "SELECT * FROM smartregression.web_architecture_jobs WHERE "
                    "owner_id=:owner AND project_id=:project AND input_digest=:digest AND "
                    "status NOT IN ('failed','interrupted') ORDER BY created_at DESC LIMIT 1",
                    owner=owner,
                    project=project,
                    digest=digest,
                )
                .mappings()
                .first()
            )
            if same:
                return job_view(same), False
            if current.archived:
                raise AuthFailure("project_archived", 409)
            active = active_work(tx)
            if owner in {str(x) for x in active} or len(active) >= 2:
                raise AuthFailure("analysis_busy", 409)
            row = (
                tx.execute(
                    "INSERT INTO smartregression.web_architecture_jobs "
                    "(id,owner_id,project_id,commit,idempotency_key,i"
                    "nput_digest,status,phase,request,profile) "
                    "VALUES(:id,:owner,:project,:sha,:key,:digest,'qu"
                    "eued','Đang chờ đọc kiến trúc',"
                    "CAST(:request AS jsonb),:profile) RETURNING *",
                    id=str(uuid4()),
                    owner=owner,
                    project=project,
                    sha=sha,
                    key=key,
                    digest=digest,
                    request=packed(request),
                    profile=PROFILE,
                )
                .mappings()
                .one()
            )
            tx.activity(owner, project, "architecture_requested", str(row["id"]))
            return job_view(row), True

    def get(self, owner, project, identity=None, *, scope=""):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            row = (
                tx.execute(
                    "SELECT * FROM smartregression.web_architecture_jobs WHERE "
                    "owner_id=:owner AND project_id=:project "
                    + ("AND id=:id " if identity else "")
                    + (
                        "AND profile=:profile AND COALESCE(request->>'scope','')=:scope "
                        "AND request->>'analyzer_version'=:analyzer "
                        if not identity
                        else ""
                    )
                    + "ORDER BY created_at DESC,id DESC LIMIT 1",
                    owner=owner,
                    project=project,
                    id=identity,
                    profile=PROFILE,
                    scope=scope,
                    analyzer=ANALYZER_VERSION,
                )
                .mappings()
                .first()
            )
            if row and row["status"] in {"queued", "running"}:
                expires = row["lease_until"] or row["updated_at"] + timedelta(seconds=180)
                if expires < datetime.now(UTC):
                    row = {
                        **row,
                        "status": "interrupted",
                        "phase": "Tác vụ bị gián đoạn; dữ liệu đã đọc vẫn được giữ",
                    }
            return job_view(row) if row else None

    def claim(self, owner, project, identity, *, resume=False):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.execute("SELECT pg_advisory_xact_lock(741031)")
            tx.lock_owner(owner)
            current = tx.get(owner, project, lock=True)
            if current.archived:
                raise AuthFailure("project_archived", 409)
            self.recover(tx)
            if resume:
                active = active_work(tx)
                if owner in {str(x) for x in active} or len(active) >= 2:
                    raise AuthFailure("analysis_busy", 409)
            lease = str(uuid4())
            row = (
                tx.execute(
                    "UPDATE smartregression.web_architecture_jobs SET status='running',"
                    "error_code=NULL,lease=:lease,lease_until=now()+i"
                    "nterval '180 seconds',updated_at=now() "
                    "WHERE owner_id=:owner AND project_id=:project AND id=:id AND status "
                    + ("IN ('failed','interrupted') " if resume else "='queued' ")
                    + "RETURNING *",
                    owner=owner,
                    project=project,
                    id=identity,
                    lease=lease,
                )
                .mappings()
                .first()
            )
            return (job_view(row), dict(row["request"]), lease) if row else None

    @staticmethod
    def fence(tx, owner, project, identity, lease):
        tx.lock_owner(owner)
        if tx.get(owner, project, lock=True).archived:
            raise AuthFailure("project_archived", 409)
        row = tx.execute(
            "UPDATE smartregression.web_architecture_jobs SET "
            "lease_until=now()+interval '180 seconds',updated_at=now() WHERE "
            "owner_id=:owner AND project_id=:project AND id=:id AND lease=:lease "
            "AND status='running' AND lease_until>now() RETURNING id",
            owner=owner,
            project=project,
            id=identity,
            lease=lease,
        ).first()
        if not row:
            raise AuthFailure("architecture_lease_lost", 409)

    def progress(
        self,
        owner,
        project,
        identity,
        lease,
        phase,
        processed=0,
        total=0,
        *,
        status="running",
        error=None,
        stage=None,
        diagnostics=None,
    ):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            self.fence(tx, owner, project, identity, lease)
            tx.execute(
                "UPDATE smartregression.web_architecture_jobs SET phase=:phase,processed=:done,"
                "total=:total,status=:status,error_code=:error,progress=progress "
                "|| CAST(:progress AS jsonb) WHERE id=:id",
                id=identity,
                phase=phase,
                done=processed,
                total=total,
                status=status,
                error=error,
                progress=packed(
                    {
                        stage or "current": {"processed": processed, "total": total},
                        **({"diagnostics": diagnostics} if diagnostics is not None else {}),
                    }
                ),
            )

    def heartbeat(self, owner, project, identity, lease):
        with database_transaction(self.engine) as conn:
            self.fence(BoundProjectStore(conn), owner, project, identity, lease)

    def records(self, owner, project, commit, table, *, key=None, profile=PROFILE, kind=None):
        assert table in {"web_architecture_sources", "web_architecture_documents"}
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            rows = tx.execute(
                "SELECT key,payload,payload_digest FROM smartregression."
                + table
                + " WHERE owner_id=:owner AND project_id=:project AND profile=:profile "
                + ("AND commit=:commit " if commit else "")
                + ("AND key=:key " if key else "")
                + ("AND payload->>'artifact_kind'=:kind " if kind else "")
                + "ORDER BY created_at,key",
                owner=owner,
                project=project,
                profile=profile,
                commit=commit,
                key=key,
                kind=kind,
            ).mappings()
            result = {}
            for row in rows:
                if signature(row["payload"]) != row["payload_digest"]:
                    raise AuthFailure("snapshot_integrity_failed", 503)
                result[row["key"]] = row["payload"]
            return result

    def sources(self, owner, project, commit):
        return self.records(owner, project, commit, "web_architecture_sources")

    def source_version(self, owner, project, commit):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            row = (
                tx.execute(
                    "SELECT count(*) AS count,max(created_at) AS latest FROM "
                    "smartregression.web_architecture_sources WHERE owner_id=:owner "
                    "AND project_id=:project AND commit=:sha AND profile=:profile",
                    owner=owner,
                    project=project,
                    sha=commit,
                    profile=PROFILE,
                )
                .mappings()
                .one()
            )
            return row["count"], row["latest"].isoformat() if row["latest"] else ""

    def reusable_sources(self, owner, project, commit, entries):
        if not entries:
            return {}
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            rows = (
                tx.execute(
                    "SELECT DISTINCT ON (s.key) s.key,s.payload,s.payload_digest "
                    "FROM smartregression.web_architecture_sources s "
                    "JOIN jsonb_to_recordset(CAST(:expected AS jsonb)) "
                    "AS wanted(path text,blob_sha text) ON s.key=wanted.path "
                    "AND s.payload->>'blob_sha'=wanted.blob_sha "
                    "WHERE s.owner_id=:owner AND s.project_id=:project AND s.commit<>:sha "
                    "AND s.profile IN (:profile,'system-architecture/1') "
                    "ORDER BY s.key,s.created_at DESC",
                    owner=owner,
                    project=project,
                    sha=commit,
                    profile=PROFILE,
                    expected=packed([{"path": e.path, "blob_sha": e.blob_id} for e in entries]),
                )
                .mappings()
                .all()
            )
            values = {}
            for row in rows:
                if signature(row["payload"]) != row["payload_digest"]:
                    raise AuthFailure("snapshot_integrity_failed", 503)
                values[row["key"]] = row["payload"]
            return values

    def reusable_facts(self, owner, project, commit, keys):
        if not keys:
            return {}
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            rows = (
                tx.execute(
                    "SELECT DISTINCT ON (key) key,payload,payload_digest FROM "
                    "smartregression.web_architecture_documents WHERE owner_id=:owner "
                    "AND project_id=:project AND commit<>:sha AND profile=:profile "
                    "AND key=ANY(CAST(:keys AS text[])) "
                    "AND payload->>'artifact_kind'='system_parser_facts' "
                    "ORDER BY key,created_at DESC",
                    owner=owner,
                    project=project,
                    sha=commit,
                    profile=PROFILE,
                    keys=list(keys),
                )
                .mappings()
                .all()
            )
            values = {}
            for row in rows:
                if signature(row["payload"]) != row["payload_digest"]:
                    raise AuthFailure("snapshot_integrity_failed", 503)
                values[row["key"]] = row["payload"]
            return values

    def document(
        self, owner, project, commit=None, *, origin=None, scope="", revision=None, historical=False
    ):
        values = list(
            self.records(
                owner, project, commit, "web_architecture_documents", kind="system_architecture"
            ).values()
        )
        values = [v for v in values if v.get("artifact_kind") == "system_architecture"]
        values = [
            v
            for v in values
            if v.get("scope", "") == scope and (not revision or v.get("revision") == revision)
        ]
        if origin:
            values = [v for v in values if v["origin"] == origin]
        if not values:
            return None
        if not revision:
            current = [v for v in values if v.get("analyzer_version") == ANALYZER_VERSION]
            if current:
                values = current
            elif historical:
                analyzer = max(values, key=lambda d: d["created_at"]).get("analyzer_version")
                values = [v for v in values if v.get("analyzer_version") == analyzer]
            else:
                return None
        # A static refresh never supersedes a saved AI document for the same SHA.
        newest = max(values, key=lambda d: d["created_at"])["commit"]
        values = [v for v in values if v["commit"] == newest]
        values.sort(key=lambda d: (d["origin"] != "static", d["created_at"]))
        return SystemDocument.model_validate(values[-1])

    def legacy_document(self, owner, project, commit=None):
        values = self.records(
            owner,
            project,
            commit,
            "web_architecture_documents",
            profile="system-architecture/1",
            kind="system_architecture",
        )
        docs = [v for v in values.values() if v.get("artifact_kind") == "system_architecture"]
        return (
            SystemDocument.model_validate(max(docs, key=lambda d: d["created_at"]))
            if docs
            else None
        )

    def preview(self, owner, project, preview):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            existing = (
                tx.execute(
                    "SELECT id,expires_at FROM smartregression.web_architecture_consents "
                    "WHERE owner_id=:owner AND project_id=:project AND commit=:sha "
                    "AND profile=:profile AND context_hash=:hash AND expires_at>now() "
                    "ORDER BY created_at DESC LIMIT 1",
                    owner=owner,
                    project=project,
                    sha=preview.commit,
                    profile=PROFILE,
                    hash=preview.context_hash,
                )
                .mappings()
                .first()
            )
            if existing:
                return preview.model_copy(
                    update={
                        "preview_id": str(existing["id"]),
                        "expires_at": existing["expires_at"].isoformat(),
                    }
                )
            row = (
                tx.execute(
                    (
                        "INSERT INTO smartregression.web_architecture_consents "
                        "(id,owner_id,project_id,commit,profile,context_hash,manifest,expi"
                        "res_at) VALUES(:id,:owner,:project,:sha,:profile,:hash,CAST(:mani"
                        "fest AS jsonb),now()+interval '24 hours') RETURNING id,expires_at"
                    ),
                    id=str(uuid4()),
                    owner=owner,
                    project=project,
                    sha=preview.commit,
                    profile=PROFILE,
                    hash=preview.context_hash,
                    manifest=packed(
                        {
                            "scope": preview.scope,
                            "files": preview.files,
                            "generation_limit": preview.generation_limit,
                        }
                    ),
                )
                .mappings()
                .one()
            )
            return preview.model_copy(
                update={"preview_id": str(row["id"]), "expires_at": row["expires_at"].isoformat()}
            )

    def consent(self, owner, project, identity, sha, digest):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            row = (
                tx.execute(
                    (
                        "SELECT manifest FROM smartregression.web_architecture_consents "
                        "WHERE owner_id=:owner AND project_id=:project AND id::text=:id "
                        "AND commit=:sha AND profile=:profile AND context_hash=:hash AND "
                        "expires_at>now()"
                    ),
                    owner=owner,
                    project=project,
                    id=identity,
                    sha=sha,
                    profile=PROFILE,
                    hash=digest,
                )
                .mappings()
                .first()
            )
            if not row:
                raise AuthFailure("architecture_consent_expired", 409)
            return row["manifest"]

    def save(self, owner, project, identity, lease, commit, table, entries):
        assert table in {"web_architecture_sources", "web_architecture_documents"}
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            self.fence(tx, owner, project, identity, lease)
            for key, value in entries.items():
                inserted = tx.execute(
                    "INSERT INTO smartregression."
                    + table
                    + " (owner_id,project_id,commit,profile,key,payload,payload_digest) "
                    "VALUES(:owner,:project,:commit,:profile,:key,CAST(:payload AS jsonb),:digest) "
                    "ON CONFLICT DO NOTHING RETURNING key",
                    owner=owner,
                    project=project,
                    commit=commit,
                    profile=PROFILE,
                    key=key,
                    payload=packed(value),
                    digest=signature(value),
                ).first()
                if not inserted:
                    old = tx.execute(
                        "SELECT payload_digest FROM smartregression."
                        + table
                        + " WHERE owner_id=:owner AND project_id=:project AND commit=:commit "
                        "AND profile=:profile AND key=:key",
                        owner=owner,
                        project=project,
                        commit=commit,
                        profile=PROFILE,
                        key=key,
                    ).scalar_one()
                    if old != signature(value):
                        raise AuthFailure("snapshot_conflict", 409)

    def step(self, owner, project, identity, ordinal, *, lease=None, ai_request=None, payload=None):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            # Composite FK also rejects a mismatched owner/project/job parent.
            if ai_request or payload is not None:
                self.fence(tx, owner, project, identity, lease)
                tx.execute(
                    "INSERT INTO smartregression.web_architecture_job_steps "
                    "(owner_id,project_id,job_id,ordinal,ai_request_id,payload,payload_digest) "
                    "VALUES(:owner,:project,:job,:ordinal,:ai,CAST(:payload AS jsonb),:digest) "
                    "ON CONFLICT(job_id,ordinal) DO UPDATE SET "
                    "payload=COALESCE(web_architecture_job_steps.payload,EXCLUDED.payload),"
                    "payload_digest=COALESCE(web_architecture_job_ste"
                    "ps.payload_digest,EXCLUDED.payload_digest)",
                    owner=owner,
                    project=project,
                    job=identity,
                    ordinal=ordinal,
                    ai=ai_request,
                    payload=packed(payload) if payload is not None else None,
                    digest=signature(payload) if payload is not None else None,
                )
            row = (
                tx.execute(
                    "SELECT * FROM smartregression.web_architecture_job_steps WHERE "
                    "owner_id=:owner AND project_id=:project AND job_id=:id AND ordinal=:ordinal",
                    owner=owner,
                    project=project,
                    id=identity,
                    ordinal=ordinal,
                )
                .mappings()
                .first()
            )
            if (
                row
                and row["payload"] is not None
                and signature(row["payload"]) != row["payload_digest"]
            ):
                raise AuthFailure("snapshot_integrity_failed", 503)
            return dict(row) if row else None
