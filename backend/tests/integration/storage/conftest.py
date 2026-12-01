"""Only the opt-in harness-created PostgreSQL container may supply DB fixtures."""

import json
import os
import re
import subprocess
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import URL

from smartregression.adapters.storage.config import DatabaseSettings
from smartregression.adapters.storage.connection import database_engine

ROOT = Path(__file__).resolve().parents[4]


@pytest.fixture(scope="session")
def storage_context():
    raw = os.environ.get("SMARTREGRESSION_KH_TEST_CONTEXT")
    if raw is None:
        pytest.skip("Run scripts/storage/verify.ps1 for a dedicated real PostgreSQL test container")
    context = json.loads(raw)
    assert re.fullmatch(r"[a-f0-9]{64}", context["container_id"])
    assert re.fullmatch(r"[a-f0-9]{32}", context["nonce"])
    labels = json.loads(
        subprocess.check_output(
            ["docker", "inspect", "--format", "{{json .Config.Labels}}", context["container_id"]],
            timeout=15,
        )
    )
    assert labels.get("smartregression.kh-storage-test") == context["nonce"]
    ports = json.loads(
        subprocess.check_output(
            [
                "docker",
                "inspect",
                "--format",
                "{{json .NetworkSettings.Ports}}",
                context["container_id"],
            ],
            timeout=15,
        )
    )
    assert ports["5432/tcp"] == [{"HostIp": "127.0.0.1", "HostPort": str(context["port"])}]
    return context


@pytest.fixture(scope="session")
def engines(storage_context):
    def settings(user, password_key, database="smartregression_kh_test"):
        return DatabaseSettings(
            URL.create(
                "postgresql+psycopg",
                username=user,
                password=storage_context[password_key],
                host="127.0.0.1",
                port=storage_context["port"],
                database=database,
                query={"sslmode": "disable"},
            ),
            allow_loopback_test=True,
        )

    with (
        database_engine(settings("smartregression_migrator", "migration_password")) as owner,
        database_engine(settings("smartregression_runtime", "runtime_password")) as runtime,
        database_engine(
            settings("smartregression_migrator", "migration_password", "smartregression_kh_failure")
        ) as failure,
    ):
        with owner.connect() as connection:
            assert (
                connection.scalar(sa.text("SELECT current_database()")) == "smartregression_kh_test"
            )
            assert int(connection.scalar(sa.text("SHOW server_version_num"))) // 10000 == 17
        yield owner, runtime, failure


def alembic_config(connection):
    config = Config(str(ROOT / "alembic.ini"))
    config.attributes["connection"] = connection
    return config


@pytest.fixture(scope="session")
def migrated(engines):
    owner, runtime, failure = engines
    with owner.connect() as connection:
        command.upgrade(alembic_config(connection), "20261103_01")
    with owner.begin() as connection:
        connection.execute(
            sa.text(
                "INSERT INTO smartregression.repositories "
                "(repository_id,source_kind) VALUES ('upgrade-sentinel','local')"
            )
        )
    with owner.connect() as connection:
        command.upgrade(alembic_config(connection), "head")
        command.upgrade(alembic_config(connection), "head")
    with owner.begin() as connection:
        assert (
            connection.scalar(
                sa.text(
                    "SELECT count(*) FROM smartregression.repositories "
                    "WHERE repository_id='upgrade-sentinel'"
                )
            )
            == 1
        )
        connection.execute(
            sa.text("GRANT USAGE ON SCHEMA smartregression TO smartregression_runtime")
        )
        connection.execute(
            sa.text(
                "GRANT SELECT,INSERT,UPDATE,DELETE ON smartregression.web_assistant_threads,"
                "smartregression.web_assistant_messages,smartregression.web_repo_watches,"
                "smartregression.web_change_notifications,smartregression.web_github_deliveries "
                "TO smartregression_runtime"
            )
        )
        connection.execute(
            sa.text(
                "GRANT SELECT,INSERT,DELETE ON smartregression.web_reporting_views "
                "TO smartregression_runtime"
            )
        )
        connection.execute(
            sa.text(
                "GRANT SELECT, INSERT, UPDATE ON smartregression.web_users, "
                "smartregression.web_sessions, smartregression.web_account_tokens, "
                "smartregression.web_rate_limits, smartregression.web_projects, "
                "smartregression.web_runs, "
                "smartregression.web_notes, smartregression.web_view_states, "
                "smartregression.web_diagram_states,smartregressi"
                "on.web_repository_jobs,smartregression.web_archi"
                "tecture_jobs,smartregression.web_architecture_jo"
                "b_steps "
                "TO smartregression_runtime"
            )
        )
        connection.execute(
            sa.text(
                "GRANT SELECT ON smartregression.web_ai_campaigns, smartregression.web_ai_grants "
                "TO smartregression_runtime"
            )
        )
        connection.execute(
            sa.text(
                "GRANT SELECT,INSERT,UPDATE ON smartregression.web_repository_metadata, "
                "smartregression.web_repository_sync_checks,smartregression.web_github_rate"
                "_limits, "
                "smartregression.web_ai_requests "
                "TO smartregression_runtime"
            )
        )
        connection.execute(
            sa.text(
                "GRANT SELECT,INSERT ON smartregression.web_archi"
                "tecture_sources,smartregression.web_architecture"
                "_documents,smartregression.web_architecture_consents,smartregression.web_repository_files,"
                " "
                "smartregression.web_architectures,smartregression.web_diagrams, "
                "smartregression.web_explorer_snapshots, "
                "smartregression.web_scenarios TO smartregression_runtime"
            )
        )
        connection.execute(
            sa.text(
                "GRANT SELECT,INSERT ON smartregression.web_activity TO smartregression_runtime"
            )
        )
        connection.execute(
            sa.text(
                "GRANT SELECT, INSERT ON smartregression.repositories, smartregression.snapshots, "
                "smartregression.analysis_runs, smartregression.artifacts, "
                "smartregression.run_reports, smartregression.evidence_bundles, "
                "smartregression.run_stage_payloads "
                "TO smartregression_runtime"
            )
        )
        connection.execute(
            sa.text(
                "GRANT SELECT, INSERT ON smartregression.test_inventories, "
                "smartregression.test_cases "
                "TO smartregression_runtime"
            )
        )
        connection.execute(
            sa.text("REVOKE ALL ON smartregression.alembic_version FROM smartregression_runtime")
        )
        connection.execute(
            sa.text(
                "GRANT SELECT, INSERT ON smartregression.index_chunks TO smartregression_runtime"
            )
        )
        connection.execute(
            sa.text(
                "GRANT SELECT, INSERT ON smartregression.knowledge_indexes "
                "TO smartregression_runtime"
            )
        )
        connection.execute(
            sa.text(
                "GRANT UPDATE (state, attempt_id, error_code) ON smartregression.knowledge_indexes "
                "TO smartregression_runtime"
            )
        )
    return owner, runtime, failure
