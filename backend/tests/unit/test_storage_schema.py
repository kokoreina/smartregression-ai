from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy.dialects.postgresql import dialect
from sqlalchemy.schema import CreateTable

from smartregression.adapters.storage.schema import metadata


def test_foundation_and_inventory_have_scoped_keys_and_foreign_keys():
    assert set(metadata.tables) == {
        "smartregression." + name
        for name in (
            "repositories",
            "snapshots",
            "analysis_runs",
            "artifacts",
            "run_reports",
            "run_stage_payloads",
            "evidence_bundles",
            "test_inventories",
            "test_cases",
            "knowledge_indexes",
            "index_chunks",
            "web_users",
            "web_sessions",
            "web_account_tokens",
            "web_rate_limits",
            "web_projects",
            "web_activity",
            "web_runs",
            "web_ai_campaigns",
            "web_ai_grants",
            "web_ai_requests",
            "web_explorer_snapshots",
            "web_notes",
            "web_view_states",
            "web_diagrams",
            "web_diagram_states",
            "web_repository_jobs",
            "web_repository_files",
            "web_architectures",
            "web_repository_metadata",
            "web_repository_sync_checks",
            "web_github_rate_limits",
            "web_architecture_jobs",
            "web_architecture_sources",
            "web_architecture_documents",
            "web_architecture_job_steps",
            "web_architecture_consents",
            "web_chat_contexts",
            "web_chat_threads",
            "web_chat_messages",
            "web_chat_consents",
            "web_scenarios",
            "web_reporting_views",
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
    }
    runs = metadata.tables["smartregression.analysis_runs"]
    assert list(runs.primary_key.columns.keys()) == ["repository_id", "run_id"]
    reports = metadata.tables["smartregression.run_reports"]
    assert list(reports.primary_key.columns.keys()) == ["repository_id", "run_id", "report_id"]
    assert {tuple(fk.column_keys) for fk in reports.foreign_key_constraints} == {
        ("repository_id", "run_id"),
        ("repository_id", "run_id", "artifact_id"),
    }
    claims = metadata.tables["smartregression.run_stage_payloads"]
    assert list(claims.primary_key.columns.keys()) == ["repository_id", "run_id", "stage_name"]
    assert {tuple(fk.column_keys) for fk in claims.foreign_key_constraints} == {
        ("repository_id", "run_id"),
    }
    for table in metadata.tables.values():
        assert table.schema == "smartregression"
        for fk in table.foreign_key_constraints:
            assert fk.ondelete == "RESTRICT" and fk.onupdate == "RESTRICT"
    sql = str(CreateTable(reports).compile(dialect=dialect()))
    assert "stage_summary" in sql and "JSONB" in sql
    assert "NaN" in sql and "Infinity" in sql


def test_migration_chain_has_one_head_and_ordered_revisions():
    root = Path(__file__).resolve().parents[3]
    config = Config(str(root / "alembic.ini"))
    script = ScriptDirectory.from_config(config)
    assert script.get_heads() == ["20261205_30"]
    assert [(r.revision, r.down_revision) for r in script.walk_revisions()] == [
        ("20261205_30", "20261205_29"),
        ("20261205_29", "20261204_28"),
        ("20261204_28", "20261204_27"),
        ("20261204_27", "20261203_26"),
        ("20261203_26", "20261202_25"),
        ("20261202_25", "20261201_24"),
        ("20261201_24", "20261201_23"),
        ("20261201_23", "20261201_22"),
        ("20261201_22", "20261201_21"),
        ("20261201_21", "20261201_20"),
        ("20261201_20", "20261130_19"),
        ("20261130_19", "20261128_18"),
        ("20261128_18", "20261123_17"),
        ("20261123_17", "20261119_16"),
        ("20261119_16", "20261115_15"),
        ("20261115_15", "20261115_14"),
        ("20261115_14", "20261115_13"),
        ("20261115_13", "20261115_12"),
        ("20261115_12", "20261115_11"),
        ("20261115_11", "20261115_10"),
        ("20261115_10", "20261115_09"),
        ("20261115_09", "20261115_08"),
        ("20261115_08", "20261115_07"),
        ("20261115_07", "20261109_06"),
        ("20261109_06", "20261105_05"),
        ("20261105_05", "20261104_04"),
        ("20261104_04", "20261104_03"),
        ("20261104_03", "20261103_02"),
        ("20261103_02", "20261103_01"),
        ("20261103_01", None),
    ]
