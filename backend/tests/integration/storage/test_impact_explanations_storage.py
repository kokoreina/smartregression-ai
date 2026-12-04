"""Real PostgreSQL 17 tests for shared web_impact_explanations under least-privilege runtime."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from smartregression.adapters.storage.project_store import PostgresProjectStore
from smartregression.adapters.storage.repository_job_store import PostgresRepositoryJobStore
from smartregression.application.projects import ProjectService
from smartregression.contracts.projects import ProjectCreate


def _seed_owner_and_project(migrated):
    owner_engine, runtime, _ = migrated
    owner_id = str(uuid4())
    with owner_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO smartregression.web_users "
                "(id, email, display_name, password_hash, verified) "
                "VALUES (:id, :email, 'Impact Owner', 'unused', true)"
            ),
            {"id": owner_id, "email": f"impact-{owner_id[:8]}@example.com"},
        )
    projects = ProjectService(PostgresProjectStore(runtime), lambda _url: None)
    project = projects.create(
        owner_id,
        ProjectCreate(
            title="Impact Explanations Storage Test",
            repository_url=f"https://github.com/impact-org/repo-{owner_id[:8]}",
        ),
    )
    return owner_engine, runtime, owner_id, str(project.id)


def test_runtime_saves_reads_lists_and_upserts_impact_explanations(migrated):
    _, runtime, owner_id, project_id = _seed_owner_and_project(migrated)
    store = PostgresRepositoryJobStore(runtime)
    commit = "a" * 40
    base = "b" * 40
    now = datetime(2026, 12, 4, 12, 30, 0, tzinfo=UTC).isoformat()

    payload_v1 = {
        "schema_version": "1.0.0",
        "target_commit": commit,
        "base_commit": base,
        "source_path": "backend/src/app/auth.py",
        "impacted_path": "backend/src/app/mail.py",
        "provider": "NVIDIA Nemotron",
        "model": "nvidia/nemotron-3.5-lightning-30b-a3b",
        "created_at": now,
        "ai_request_id": None,
        "role_summary": "Adapter gửi email xác thực.",
        "why_impacted": "Chỉ nhập MailDeliveryError không bị chỉnh sửa.",
        "risk_assessment": "low",
        "risk_reason": "Không chạm phương thức AuthService.link_github vừa sửa.",
        "what_to_test": ["Kiểm tra import module auth."],
        "limitations": ["Phân tích tĩnh chưa chạy test runtime."],
        "evidence_paths": ["backend/src/app/auth.py", "backend/src/app/mail.py"],
    }

    saved = store.save_impact_explanation(
        owner_id,
        project_id,
        commit,
        base,
        "backend/src/app/auth.py",
        "backend/src/app/mail.py",
        "1" * 64,
        "NVIDIA Nemotron",
        "nvidia/nemotron-3.5-lightning-30b-a3b",
        None,
        payload_v1,
    )
    assert saved.risk_assessment == "low"
    assert saved.impacted_path == "backend/src/app/mail.py"

    fetched = store.get_impact_explanation(
        owner_id,
        project_id,
        commit,
        base,
        "backend/src/app/auth.py",
        "backend/src/app/mail.py",
    )
    assert fetched is not None
    assert fetched.role_summary == payload_v1["role_summary"]

    # Upsert on same unique key updates cleanly without creating duplicates
    payload_v2 = {**payload_v1, "role_summary": "Adapter SMTP gửi email tài khoản (đã cập nhật)."}
    updated = store.save_impact_explanation(
        owner_id,
        project_id,
        commit,
        base,
        "backend/src/app/auth.py",
        "backend/src/app/mail.py",
        "2" * 64,
        "NVIDIA Nemotron",
        "nvidia/nemotron-3.5-lightning-30b-a3b",
        None,
        payload_v2,
    )
    assert updated.role_summary == payload_v2["role_summary"]

    listed = store.list_impact_explanations(owner_id, project_id, commit, base)
    assert len(listed) == 1
    assert listed[0].role_summary == payload_v2["role_summary"]

    # Root commit (base=None -> base_commit_key='') works cleanly
    root_payload = {**payload_v1, "base_commit": None, "impacted_path": "backend/src/app/routes.py"}
    store.save_impact_explanation(
        owner_id,
        project_id,
        commit,
        None,
        "backend/src/app/auth.py",
        "backend/src/app/routes.py",
        "3" * 64,
        "NVIDIA Nemotron",
        "nvidia/nemotron-3.5-lightning-30b-a3b",
        None,
        root_payload,
    )
    root_fetched = store.get_impact_explanation(
        owner_id,
        project_id,
        commit,
        None,
        "backend/src/app/auth.py",
        "backend/src/app/routes.py",
    )
    assert root_fetched is not None
    assert root_fetched.base_commit is None


def test_impact_explanations_enforces_schema_constraints_and_fk(migrated):
    owner_engine, _, owner_id, project_id = _seed_owner_and_project(migrated)

    # Invalid target_commit rejected by CHECK constraint
    with pytest.raises(IntegrityError), owner_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO smartregression.web_impact_explanations("
                "id,owner_id,project_id,target_commit,base_commit_key,"
                "source_path,impacted_path,context_hash,provider,model,explanation"
                ") VALUES ("
                ":id,:owner,:project,'not-a-sha','','a.py','b.py',:hash,'AI','m','{}'::jsonb)"
            ),
            {"id": str(uuid4()), "owner": owner_id, "project": project_id, "hash": "4" * 64},
        )

    # Foreign (owner_id, project_id) rejected by composite FK
    with pytest.raises(IntegrityError), owner_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO smartregression.web_impact_explanations("
                "id,owner_id,project_id,target_commit,base_commit_key,"
                "source_path,impacted_path,context_hash,provider,model,explanation"
                ") VALUES ("
                ":id,:owner,:project,:commit,'','a.py','b.py',:hash,'AI','m','{}'::jsonb)"
            ),
            {
                "id": str(uuid4()),
                "owner": str(uuid4()),
                "project": project_id,
                "commit": "a" * 40,
                "hash": "4" * 64,
            },
        )
