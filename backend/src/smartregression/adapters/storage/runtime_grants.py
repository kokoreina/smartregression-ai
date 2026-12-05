"""Single source of truth for least-privilege web runtime PostgreSQL grants & readiness checks.

Migration scripts (prepare_local, migrate_local, deploy/local/migrate) share this module so fresh
clones, upgrades and Docker Compose stay in sync. Runtime roles never receive DDL privileges or
access to alembic_version.
"""

from __future__ import annotations

import logging
import re

from sqlalchemy import text

EXPECTED_SCHEMA_REVISION = "20261205_30"

_ROLE_RE = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")

WEB_READ_ONLY_TABLES: tuple[str, ...] = (
    "web_ai_campaigns",
    "web_ai_grants",
)

WEB_APPEND_ONLY_TABLES: tuple[str, ...] = (
    "repositories",
    "snapshots",
    "analysis_runs",
    "artifacts",
    "run_reports",
    "evidence_bundles",
    "run_stage_payloads",
    "web_activity",
    "web_explorer_snapshots",
    "web_scenarios",
    "web_diagrams",
    "web_repository_files",
    "web_architecture_sources",
    "web_architecture_documents",
    "web_architecture_consents",
    "web_chat_contexts",
    "web_architectures",
)

WEB_MUTABLE_TABLES: tuple[str, ...] = (
    "web_users",
    "web_sessions",
    "web_account_tokens",
    "web_rate_limits",
    "web_projects",
    "web_runs",
    "web_ai_requests",
    "web_notes",
    "web_view_states",
    "web_diagram_states",
    "web_repository_metadata",
    "web_repository_sync_checks",
    "web_github_rate_limits",
    "web_repository_jobs",
    "web_architecture_jobs",
    "web_architecture_job_steps",
    "web_chat_threads",
    "web_chat_messages",
    "web_chat_consents",
)

WEB_EPHEMERAL_TABLES: tuple[str, ...] = ("web_reporting_views",)

WEB_CRUD_TABLES: tuple[str, ...] = (
    "web_assistant_threads",
    "web_assistant_messages",
    "web_repo_watches",
    "web_change_notifications",
    "web_github_deliveries",
    "web_project_members",
    "web_project_invites",
    "web_commit_notifications",
    "web_commit_notification_reads",
    "web_impact_explanations",
    "web_commit_impact_acks",
)

ALL_WEB_RUNTIME_TABLES: frozenset[str] = frozenset(
    (
        *WEB_READ_ONLY_TABLES,
        *WEB_APPEND_ONLY_TABLES,
        *WEB_MUTABLE_TABLES,
        *WEB_EPHEMERAL_TABLES,
        *WEB_CRUD_TABLES,
    )
)

# Tables introduced in recent migrations; used for fast startup privilege probes.
LATEST_MIGRATION_SENTINEL_TABLES: tuple[str, ...] = (
    "web_project_members",
    "web_project_invites",
    "web_commit_notifications",
    "web_commit_notification_reads",
    "web_impact_explanations",
    "web_commit_impact_acks",
)


def _validate_role(role: str) -> str:
    if not isinstance(role, str) or not _ROLE_RE.fullmatch(role):
        raise ValueError("invalid_runtime_role")
    return role


def _table_list(tables: tuple[str, ...]) -> str:
    for name in tables:
        if not _ROLE_RE.fullmatch(name):
            raise ValueError("invalid_table_name")
    return ", ".join(f"smartregression.{name}" for name in tables)


def apply_web_runtime_grants(connection, role: str) -> None:
    """Grant exact least-privilege DML permissions to a web runtime role on a SQLAlchemy conn."""
    safe_role = _validate_role(role)
    connection.execute(text(f"GRANT USAGE ON SCHEMA smartregression TO {safe_role}"))
    connection.execute(text(f"GRANT SELECT ON {_table_list(WEB_READ_ONLY_TABLES)} TO {safe_role}"))
    connection.execute(
        text(f"GRANT SELECT, INSERT ON {_table_list(WEB_APPEND_ONLY_TABLES)} TO {safe_role}")
    )
    connection.execute(
        text(f"GRANT SELECT, INSERT, UPDATE ON {_table_list(WEB_MUTABLE_TABLES)} TO {safe_role}")
    )
    connection.execute(
        text(f"GRANT SELECT, INSERT, DELETE ON {_table_list(WEB_EPHEMERAL_TABLES)} TO {safe_role}")
    )
    connection.execute(
        text(
            f"GRANT SELECT, INSERT, UPDATE, DELETE ON {_table_list(WEB_CRUD_TABLES)} TO {safe_role}"
        )
    )
    connection.execute(text(f"REVOKE ALL ON smartregression.alembic_version FROM {safe_role}"))


def missing_runtime_tables(connection, role: str | None = None) -> list[str]:
    """Return any web runtime tables that do not exist or lack SELECT privilege for role."""
    target_role = _validate_role(role) if role is not None else None
    missing: list[str] = []
    for table in sorted(ALL_WEB_RUNTIME_TABLES):
        qualified = f"smartregression.{table}"
        exists = connection.execute(
            text("SELECT to_regclass(:name) IS NOT NULL"), {"name": qualified}
        ).scalar_one()
        if not exists:
            missing.append(table)
            continue
        if target_role is not None:
            allowed = connection.execute(
                text("SELECT has_table_privilege(:role, :name, 'SELECT')"),
                {"role": target_role, "name": qualified},
            ).scalar_one()
        else:
            allowed = connection.execute(
                text("SELECT has_table_privilege(current_user, :name, 'SELECT')"),
                {"name": qualified},
            ).scalar_one()
        if not allowed:
            missing.append(table)
    return missing


def check_runtime_schema_ready(engine) -> list[str]:
    """Read-only startup probe; warns cleanly if DB lacks latest tables or runtime grants."""
    try:
        with engine.connect() as conn:
            missing = missing_runtime_tables(conn)
    except Exception as error:
        logging.getLogger(__name__).warning(
            "Skipped runtime schema readiness probe: type=%s", type(error).__name__
        )
        return []
    if missing:
        logging.getLogger(__name__).warning(
            "Local DB schema or runtime grants are outdated (missing/unreadable: %s; "
            "expected revision %s). Run '.\\scripts\\dev\\start_local.ps1' or "
            "'python scripts/auth/migrate_local.py' to back up, migrate and grant runtime access.",
            ", ".join(missing[:8]),
            EXPECTED_SCHEMA_REVISION,
        )
    return missing
