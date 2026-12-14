"""PostgreSQL checkpoints and cross-process work admission; source never enters logs."""

import hashlib
import json
import math
from datetime import UTC, datetime
from uuid import uuid4

from smartregression.adapters.storage.connection import database_transaction
from smartregression.adapters.storage.project_store import BoundProjectStore
from smartregression.application.auth import AuthFailure
from smartregression.contracts.repository_jobs import (
    ArchitectureArtifact,
    ImpactAiExplanation,
    RepositoryJob,
    ServiceDeepAiExplanation,
    ServiceOverviewAiSummary,
)
from smartregression.core.explorer.graph import PARSER_CONFIG
from smartregression.core.explorer.service_impact import sanitize_service_deep_ai_dict
from smartregression.core.explorer.web_index import PROFILE

SERVICE_OVERVIEW_CACHE_KEY = "__service_overview__"
SERVICE_DEEP_AI_SOURCE_KEY = "__service_ai__"


def packed(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def signature(value):
    return hashlib.sha256(packed(value).encode()).hexdigest()


def view(row):
    if row is None:
        raise AuthFailure("analysis_job_not_found", 404)
    return RepositoryJob.model_validate({key: row[key] for key in RepositoryJob.model_fields})


class PostgresRepositoryJobStore:
    def __init__(self, engine):
        self.engine = engine

    @staticmethod
    def expire_leases(tx):
        # A second worker starting must not interrupt another worker's live lease.
        tx.execute(
            "UPDATE smartregression.web_repository_jobs SET status='interrupted', "
            "phase='Tác vụ bị gián đoạn; có thể tiếp tục',lease=NULL,lease_until=NULL "
            "WHERE status IN ('queued','reading','parsing','summarizing') "
            "AND COALESCE(lease_until,updated_at+interval '180 seconds')<CURRENT_TIMESTAMP"
        )

    def create(self, owner, project, body, commit, base, repository):
        parts = [PROFILE, PARSER_CONFIG, repository, body.operation, commit, base]
        if body.operation == "changes":
            parts.append("impact-explain/4")
        digest = signature(parts)
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.execute("SELECT pg_advisory_xact_lock(741031)")
            tx.lock_owner(owner)
            current = tx.get(owner, project, lock=True)
            self.expire_leases(tx)
            if current.repository_url != repository:
                raise AuthFailure("snapshot_identity_mismatch", 409)
            previous = (
                tx.execute(
                    "SELECT * FROM smartregression.web_repository_jobs WHERE "
                    "owner_id=:owner AND project_id=:project AND idempotency_key=:key",
                    owner=owner,
                    project=project,
                    key=body.idempotency_key,
                )
                .mappings()
                .first()
            )
            if previous:
                if previous["input_digest"] != digest:
                    raise AuthFailure("idempotency_conflict", 409)
                return view(previous), False
            same = (
                tx.execute(
                    "SELECT * FROM smartregression.web_repository_jobs WHERE "
                    "owner_id=:owner AND project_id=:project AND input_digest=:digest "
                    "AND status NOT IN ('failed','interrupted') ORDER BY created_at DESC "
                    "LIMIT 1",
                    owner=owner,
                    project=project,
                    digest=digest,
                )
                .mappings()
                .first()
            )
            if same:
                return view(same), False
            if current.archived:
                raise AuthFailure("project_archived", 409)
            from smartregression.adapters.storage.work_admission import active_work

            active = active_work(tx)
            if owner in {str(x) for x in active} or len(active) >= 2:
                raise AuthFailure("analysis_busy", 409)
            row = (
                tx.execute(
                    "INSERT INTO "
                    "smartregression.web_repository_jobs(id,owner_id,project_id,commit,"
                    "base,operation,input_digest,idempotency_key,status,phase) VALUES(:"
                    "id,:owner,:project,:commit,:base,:operation,:digest,:key,'queued',"
                    "'Đang chờ đọc dự án') RETURNING *",
                    id=str(uuid4()),
                    owner=owner,
                    project=project,
                    commit=commit,
                    base=base,
                    operation=body.operation,
                    digest=digest,
                    key=body.idempotency_key,
                )
                .mappings()
                .one()
            )
            tx.activity(owner, project, "repository_analysis_requested", str(row["id"]))
            return view(row), True

    def get(self, owner, project, identity):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            self.expire_leases(tx)
            return view(
                tx.execute(
                    "SELECT * FROM smartregression.web_repository_jobs WHERE "
                    "owner_id=:owner AND project_id=:project AND id=:id",
                    owner=owner,
                    project=project,
                    id=identity,
                )
                .mappings()
                .first()
            )

    def listing(self, owner, project, cursor=None, limit=25):
        from smartregression.application.projects import decode_cursor, page_cursor
        from smartregression.contracts.repository_jobs import RepositoryJobPage

        position = decode_cursor(cursor)
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            rows = (
                tx.execute(
                    "SELECT * FROM smartregression.web_repository_jobs "
                    "WHERE owner_id=:owner AND project_id=:project "
                    + ("AND (created_at,id)<(:stamp,CAST(:last AS uuid)) " if position else "")
                    + "ORDER BY created_at DESC,id DESC LIMIT :limit",
                    owner=owner,
                    project=project,
                    limit=limit + 1,
                    **({"stamp": position[0], "last": position[1]} if position else {}),
                )
                .mappings()
                .all()
            )
            values = [view(r) for r in rows]
            return RepositoryJobPage(items=values[:limit], next_cursor=page_cursor(values, limit))

    def latest_job(self, owner, project, commit=None):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            self.expire_leases(tx)
            row = (
                tx.execute(
                    "SELECT * FROM smartregression.web_repository_jobs WHERE "
                    "owner_id=:owner AND project_id=:project "
                    + ("AND commit=:commit " if commit else "")
                    + "ORDER BY created_at DESC LIMIT 1",
                    owner=owner,
                    project=project,
                    commit=commit,
                )
                .mappings()
                .first()
            )
            return view(row) if row else None

    def start(self, owner, project, identity):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            lease = str(uuid4())
            row = tx.execute(
                "UPDATE smartregression.web_repository_jobs SET "
                "status='reading',lease=:lease,lease_until=CURRENT_TIMESTAMP+interval "
                "'180 seconds',updated_at=CURRENT_TIMESTAMP WHERE id=:id AND "
                "owner_id=:owner AND project_id=:project AND status='queued' RETURNING id",
                lease=lease,
                id=identity,
                owner=owner,
                project=project,
            ).first()
            return lease if row else None

    def progress(
        self,
        owner,
        project,
        identity,
        lease,
        processed,
        total,
        phase,
        status="reading",
        result=None,
        error=None,
    ):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            row = tx.execute(
                "UPDATE smartregression.web_repository_jobs SET "
                "processed=:processed,total=:total,phase=:phase,status=:status,result=C"
                "AST(:result AS jsonb),error_code=:error,lease_until=CURRENT_TIMESTAMP+"
                "interval '180 seconds',updated_at=CURRENT_TIMESTAMP WHERE id=:id AND o"
                "wner_id=:owner AND project_id=:project AND lease=:lease AND status IN "
                "('reading','parsing','summarizing') RETURNING id",
                processed=processed,
                total=total,
                phase=phase,
                status=status,
                result=packed(result) if result is not None else None,
                error=error,
                id=identity,
                owner=owner,
                project=project,
                lease=lease,
            ).first()
            if not row:
                raise AuthFailure("analysis_lease_lost", 409)

    def resume(self, owner, project, identity):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.execute("SELECT pg_advisory_xact_lock(741031)")
            tx.lock_owner(owner)
            current = tx.get(owner, project, lock=True)
            if current.archived:
                raise AuthFailure("project_archived", 409)
            previous = tx.execute(
                "SELECT result FROM smartregression.web_repository_jobs WHERE owner_id="
                ":owner AND project_id=:project AND id=:id",
                owner=owner,
                project=project,
                id=identity,
            ).scalar_one_or_none()
            if previous and previous.get("retry_at"):
                remaining = math.ceil(
                    (
                        datetime.fromisoformat(previous["retry_at"]) - datetime.now(UTC)
                    ).total_seconds()
                )
                if remaining > 0:
                    raise AuthFailure("github_rate_limit", 429, retry_after=remaining)
            from smartregression.adapters.storage.work_admission import active_work

            active = active_work(tx)
            if owner in {str(x) for x in active} or len(active) >= 2:
                raise AuthFailure("analysis_busy", 409)
            row = (
                tx.execute(
                    "UPDATE smartregression.web_repository_jobs SET "
                    "status='queued',error_code=NULL,lease=NULL,lease_until=NULL,phase="
                    "'Tiếp tục từ dữ liệu đã đọc',updated_at=CURRENT_TIMESTAMP WHERE ow"
                    "ner_id=:owner AND project_id=:project AND id=:id AND status IN ('i"
                    "nterrupted','failed') RETURNING *",
                    owner=owner,
                    project=project,
                    id=identity,
                )
                .mappings()
                .first()
            )
            if row is None:
                raise AuthFailure("analysis_not_resumable", 409)
            return view(row)

    def recover(self):
        with database_transaction(self.engine) as conn:
            self.expire_leases(BoundProjectStore(conn))

    def files(self, owner, project, commit):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            rows = (
                tx.execute(
                    "SELECT path,blob_sha,payload,payload_digest FROM "
                    "smartregression.web_repository_files WHERE owner_id=:owner AND "
                    "project_id=:project AND commit=:commit AND profile=:profile",
                    owner=owner,
                    project=project,
                    commit=commit,
                    profile=PROFILE,
                )
                .mappings()
                .all()
            )
            result = {}
            for row in rows:
                if signature(row["payload"]) != row["payload_digest"]:
                    raise AuthFailure("snapshot_integrity_failed", 503)
                result[row["path"]] = {"blob_sha": row["blob_sha"], **row["payload"]}
            return result

    def reusable_files(self, owner, project, entries):
        """Reuse only immutable, verified facts for the same owned path/blob/profile."""
        expected = {entry.path: entry.blob_id for entry in entries}
        if not expected:
            return []
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            rows = (
                tx.execute(
                    "SELECT DISTINCT ON (path,blob_sha) path,blob_sha,payload,payload_digest "
                    "FROM smartregression.web_repository_files WHERE owner_id=:owner "
                    "AND project_id=:project AND profile=:profile "
                    "AND path=ANY(:paths) AND blob_sha=ANY(:blobs)",
                    owner=owner,
                    project=project,
                    profile=PROFILE,
                    paths=list(expected),
                    blobs=list(set(expected.values())),
                )
                .mappings()
                .all()
            )
            result = []
            for row in rows:
                if expected.get(row["path"]) != row["blob_sha"]:
                    continue
                if signature(row["payload"]) != row["payload_digest"]:
                    raise AuthFailure("snapshot_integrity_failed", 503)
                result.append((row["path"], row["blob_sha"], row["payload"]))
            return result

    def save_files(self, owner, project, commit, records):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            for path, blob, value in records:
                inserted = tx.execute(
                    "INSERT INTO "
                    "smartregression.web_repository_files(owner_id,project_id,commit,pr"
                    "ofile,path,blob_sha,payload,payload_digest) VALUES(:owner,:project"
                    ",:commit,:profile,:path,:blob,CAST(:payload AS jsonb),:digest) ON "
                    "CONFLICT DO NOTHING RETURNING path",
                    owner=owner,
                    project=project,
                    commit=commit,
                    profile=PROFILE,
                    path=path,
                    blob=blob,
                    payload=packed(value),
                    digest=signature(value),
                ).first()
                if not inserted:
                    previous = tx.execute(
                        "SELECT blob_sha,payload_digest FROM "
                        "smartregression.web_repository_files WHERE owner_id=:owner AND "
                        "project_id=:project AND commit=:commit AND profile=:profile AND "
                        "path=:path",
                        owner=owner,
                        project=project,
                        commit=commit,
                        profile=PROFILE,
                        path=path,
                    ).one()
                    if tuple(previous) != (blob, signature(value)):
                        raise AuthFailure("snapshot_conflict", 409)

    def architecture(self, owner, project, *, commit=None, origin=None):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            row = (
                tx.execute(
                    "SELECT payload,payload_digest FROM "
                    "smartregression.web_architectures WHERE owner_id=:owner AND "
                    "project_id=:project "
                    + ("AND commit=:commit " if commit else "")
                    + ("AND origin=:origin " if origin else "")
                    + "ORDER BY created_at DESC LIMIT 1",
                    owner=owner,
                    project=project,
                    commit=commit,
                    origin=origin,
                )
                .mappings()
                .first()
            )
            if row is None:
                return None
            if signature(row["payload"]) != row["payload_digest"]:
                raise AuthFailure("diagram_integrity_failed", 503)
            return ArchitectureArtifact.model_validate(row["payload"])

    def save_architecture(self, owner, project, artifact):
        payload = artifact.model_dump(mode="json")
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            tx.execute(
                "INSERT INTO "
                "smartregression.web_architectures(owner_id,project_id,commit,context_h"
                "ash,origin,payload,payload_digest) VALUES(:owner,:project,:commit,:has"
                "h,:origin,CAST(:payload AS jsonb),:digest) ON CONFLICT DO NOTHING",
                owner=owner,
                project=project,
                commit=artifact.commit,
                hash=artifact.context_hash,
                origin=artifact.origin,
                payload=packed(payload),
                digest=signature(payload),
            )

    def latest_impact_result(self, owner, project, target_commit, base_commit=None):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            if base_commit is not None:
                row = (
                    tx.execute(
                        "SELECT base, result FROM smartregression.web_repository_jobs "
                        "WHERE owner_id=:owner AND project_id=:project AND operation='changes' "
                        "AND commit=:commit AND base=:base "
                        "AND status IN ('completed','partial') AND result IS NOT NULL "
                        "ORDER BY created_at DESC LIMIT 1",
                        owner=owner,
                        project=project,
                        commit=target_commit,
                        base=base_commit,
                    )
                    .mappings()
                    .first()
                )
            else:
                row = (
                    tx.execute(
                        "SELECT base, result FROM smartregression.web_repository_jobs "
                        "WHERE owner_id=:owner AND project_id=:project AND operation='changes' "
                        "AND commit=:commit "
                        "AND status IN ('completed','partial') AND result IS NOT NULL "
                        "ORDER BY created_at DESC LIMIT 1",
                        owner=owner,
                        project=project,
                        commit=target_commit,
                    )
                    .mappings()
                    .first()
                )
            if row is None or not isinstance(row["result"], dict):
                return None
            return row["result"], row["base"]

    def find_cached_changes_job(self, owner, project, commit, repository, base=None):
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            if base is not None:
                digest = signature(
                    [
                        PROFILE,
                        PARSER_CONFIG,
                        repository,
                        "changes",
                        commit,
                        base,
                        "impact-explain/4",
                    ]
                )
                row = (
                    tx.execute(
                        "SELECT * FROM smartregression.web_repository_jobs "
                        "WHERE owner_id=:owner AND project_id=:project AND operation='changes' "
                        "AND commit=:commit AND base=:base AND input_digest=:digest "
                        "AND status IN ('completed','partial') AND result IS NOT NULL "
                        "ORDER BY created_at DESC LIMIT 1",
                        owner=owner,
                        project=project,
                        commit=commit,
                        base=base,
                        digest=digest,
                    )
                    .mappings()
                    .first()
                )
                return view(row) if row else None
            rows = (
                tx.execute(
                    "SELECT * FROM smartregression.web_repository_jobs "
                    "WHERE owner_id=:owner AND project_id=:project AND operation='changes' "
                    "AND commit=:commit "
                    "AND status IN ('completed','partial') AND result IS NOT NULL "
                    "ORDER BY created_at DESC LIMIT 10",
                    owner=owner,
                    project=project,
                    commit=commit,
                )
                .mappings()
                .all()
            )
            for row in rows:
                expected = signature(
                    [
                        PROFILE,
                        PARSER_CONFIG,
                        repository,
                        "changes",
                        commit,
                        row["base"],
                        "impact-explain/4",
                    ]
                )
                if row["input_digest"] == expected:
                    return view(row)
            return None

    def list_impact_explanations(self, owner, project, target_commit, base_commit=None):
        base_key = base_commit or ""
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            if base_commit is not None:
                rows = (
                    tx.execute(
                        "SELECT explanation FROM smartregression.web_impact_explanations "
                        "WHERE owner_id=:owner AND project_id=:project "
                        "AND target_commit=:commit AND base_commit_key=:base_key "
                        "AND source_path NOT IN (:svc_key, :svc_deep_key) "
                        "ORDER BY updated_at DESC LIMIT 200",
                        owner=owner,
                        project=project,
                        commit=target_commit,
                        base_key=base_key,
                        svc_key=SERVICE_OVERVIEW_CACHE_KEY,
                        svc_deep_key=SERVICE_DEEP_AI_SOURCE_KEY,
                    )
                    .mappings()
                    .all()
                )
            else:
                rows = (
                    tx.execute(
                        "SELECT explanation FROM smartregression.web_impact_explanations "
                        "WHERE owner_id=:owner AND project_id=:project "
                        "AND target_commit=:commit "
                        "AND source_path NOT IN (:svc_key, :svc_deep_key) "
                        "ORDER BY updated_at DESC LIMIT 200",
                        owner=owner,
                        project=project,
                        commit=target_commit,
                        svc_key=SERVICE_OVERVIEW_CACHE_KEY,
                        svc_deep_key=SERVICE_DEEP_AI_SOURCE_KEY,
                    )
                    .mappings()
                    .all()
                )
            items: list[ImpactAiExplanation] = []
            for r in rows:
                try:
                    items.append(ImpactAiExplanation.model_validate(r["explanation"]))
                except Exception:
                    continue
            return items

    def get_impact_explanation(
        self, owner, project, target_commit, base_commit, source_path, impacted_path
    ):
        base_key = base_commit or ""
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            row = (
                tx.execute(
                    "SELECT explanation FROM smartregression.web_impact_explanations "
                    "WHERE owner_id=:owner AND project_id=:project "
                    "AND target_commit=:commit AND base_commit_key=:base_key "
                    "AND source_path=:source_path AND impacted_path=:impacted_path",
                    owner=owner,
                    project=project,
                    commit=target_commit,
                    base_key=base_key,
                    source_path=source_path,
                    impacted_path=impacted_path,
                )
                .mappings()
                .first()
            )
            if row is None:
                return None
            return ImpactAiExplanation.model_validate(row["explanation"])

    def save_impact_explanation(
        self,
        owner,
        project,
        target_commit,
        base_commit,
        source_path,
        impacted_path,
        context_hash,
        provider,
        model,
        ai_request_id,
        explanation,
    ):
        base_key = base_commit or ""
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            row = (
                tx.execute(
                    "INSERT INTO smartregression.web_impact_explanations("
                    "id,owner_id,project_id,target_commit,base_commit_key,"
                    "source_path,impacted_path,context_hash,provider,model,"
                    "ai_request_id,explanation) VALUES("
                    ":id,:owner,:project,:commit,:base_key,:source_path,:impacted_path,"
                    ":context_hash,:provider,:model,:ai_request_id,CAST(:explanation AS jsonb)) "
                    "ON CONFLICT (owner_id,project_id,target_commit,base_commit_key,"
                    "source_path,impacted_path) DO UPDATE SET "
                    "context_hash=EXCLUDED.context_hash,provider=EXCLUDED.provider,"
                    "model=EXCLUDED.model,ai_request_id=EXCLUDED.ai_request_id,"
                    "explanation=EXCLUDED.explanation,updated_at=CURRENT_TIMESTAMP "
                    "RETURNING explanation",
                    id=str(uuid4()),
                    owner=owner,
                    project=project,
                    commit=target_commit,
                    base_key=base_key,
                    source_path=source_path,
                    impacted_path=impacted_path,
                    context_hash=context_hash,
                    provider=provider,
                    model=model,
                    ai_request_id=ai_request_id,
                    explanation=packed(explanation),
                )
                .mappings()
                .one()
            )
            return ImpactAiExplanation.model_validate(row["explanation"])

    def get_service_overview_ai(self, owner, project, target_commit, base_commit):
        base_key = base_commit or ""
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            row = (
                tx.execute(
                    "SELECT explanation FROM smartregression.web_impact_explanations "
                    "WHERE owner_id=:owner AND project_id=:project "
                    "AND target_commit=:commit AND base_commit_key=:base_key "
                    "AND source_path=:svc_key AND impacted_path=:svc_key",
                    owner=owner,
                    project=project,
                    commit=target_commit,
                    base_key=base_key,
                    svc_key=SERVICE_OVERVIEW_CACHE_KEY,
                )
                .mappings()
                .first()
            )
            if row is None:
                return None
            return ServiceOverviewAiSummary.model_validate(row["explanation"])

    def save_service_overview_ai(
        self,
        owner,
        project,
        target_commit,
        base_commit,
        context_hash,
        provider,
        model,
        ai_request_id,
        summary,
    ):
        base_key = base_commit or ""
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            row = (
                tx.execute(
                    "INSERT INTO smartregression.web_impact_explanations("
                    "id,owner_id,project_id,target_commit,base_commit_key,"
                    "source_path,impacted_path,context_hash,provider,model,"
                    "ai_request_id,explanation) VALUES("
                    ":id,:owner,:project,:commit,:base_key,:svc_key,:svc_key,"
                    ":context_hash,:provider,:model,:ai_request_id,CAST(:explanation AS jsonb)) "
                    "ON CONFLICT (owner_id,project_id,target_commit,base_commit_key,"
                    "source_path,impacted_path) DO UPDATE SET "
                    "context_hash=EXCLUDED.context_hash,provider=EXCLUDED.provider,"
                    "model=EXCLUDED.model,ai_request_id=EXCLUDED.ai_request_id,"
                    "explanation=EXCLUDED.explanation,updated_at=CURRENT_TIMESTAMP "
                    "RETURNING explanation",
                    id=str(uuid4()),
                    owner=owner,
                    project=project,
                    commit=target_commit,
                    base_key=base_key,
                    svc_key=SERVICE_OVERVIEW_CACHE_KEY,
                    context_hash=context_hash,
                    provider=provider,
                    model=model,
                    ai_request_id=ai_request_id,
                    explanation=packed(summary),
                )
                .mappings()
                .one()
            )
            return ServiceOverviewAiSummary.model_validate(row["explanation"])

    def list_service_deep_ai(
        self, owner, project, target_commit, base_commit
    ) -> dict[str, ServiceDeepAiExplanation]:
        base_key = base_commit or ""
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            rows = (
                tx.execute(
                    "SELECT impacted_path, explanation "
                    "FROM smartregression.web_impact_explanations "
                    "WHERE owner_id=:owner AND project_id=:project "
                    "AND target_commit=:commit AND base_commit_key=:base_key "
                    "AND source_path=:src_key",
                    owner=owner,
                    project=project,
                    commit=target_commit,
                    base_key=base_key,
                    src_key=SERVICE_DEEP_AI_SOURCE_KEY,
                )
                .mappings()
                .all()
            )
            result: dict[str, ServiceDeepAiExplanation] = {}
            for row in rows:
                try:
                    item = ServiceDeepAiExplanation.model_validate(
                        sanitize_service_deep_ai_dict(row["explanation"])
                    )
                    result[item.service_id] = item
                except Exception:
                    continue
            return result

    def get_service_deep_ai(
        self, owner, project, target_commit, base_commit, service_id
    ) -> ServiceDeepAiExplanation | None:
        base_key = base_commit or ""
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            row = (
                tx.execute(
                    "SELECT explanation FROM smartregression.web_impact_explanations "
                    "WHERE owner_id=:owner AND project_id=:project "
                    "AND target_commit=:commit AND base_commit_key=:base_key "
                    "AND source_path=:src_key AND impacted_path=:svc_id",
                    owner=owner,
                    project=project,
                    commit=target_commit,
                    base_key=base_key,
                    src_key=SERVICE_DEEP_AI_SOURCE_KEY,
                    svc_id=service_id,
                )
                .mappings()
                .first()
            )
            if row is None:
                return None
            return ServiceDeepAiExplanation.model_validate(
                sanitize_service_deep_ai_dict(row["explanation"])
            )

    def save_service_deep_ai(
        self,
        owner,
        project,
        target_commit,
        base_commit,
        service_id,
        context_hash,
        provider,
        model,
        ai_request_id,
        explanation,
    ) -> ServiceDeepAiExplanation:
        base_key = base_commit or ""
        with database_transaction(self.engine) as conn:
            tx = BoundProjectStore(conn)
            tx.get(owner, project)
            row = (
                tx.execute(
                    "INSERT INTO smartregression.web_impact_explanations("
                    "id,owner_id,project_id,target_commit,base_commit_key,"
                    "source_path,impacted_path,context_hash,provider,model,"
                    "ai_request_id,explanation) VALUES("
                    ":id,:owner,:project,:commit,:base_key,:src_key,:svc_id,"
                    ":context_hash,:provider,:model,:ai_request_id,CAST(:explanation AS jsonb)) "
                    "ON CONFLICT (owner_id,project_id,target_commit,base_commit_key,"
                    "source_path,impacted_path) DO UPDATE SET "
                    "context_hash=EXCLUDED.context_hash,provider=EXCLUDED.provider,"
                    "model=EXCLUDED.model,ai_request_id=EXCLUDED.ai_request_id,"
                    "explanation=EXCLUDED.explanation,updated_at=CURRENT_TIMESTAMP "
                    "RETURNING explanation",
                    id=str(uuid4()),
                    owner=owner,
                    project=project,
                    commit=target_commit,
                    base_key=base_key,
                    src_key=SERVICE_DEEP_AI_SOURCE_KEY,
                    svc_id=service_id,
                    context_hash=context_hash,
                    provider=provider,
                    model=model,
                    ai_request_id=ai_request_id,
                    explanation=packed(explanation),
                )
                .mappings()
                .one()
            )
            return ServiceDeepAiExplanation.model_validate(row["explanation"])
