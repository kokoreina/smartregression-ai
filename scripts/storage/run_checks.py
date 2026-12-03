"""Create one labelled disposable PostgreSQL container; never accept an external DSN.

Credentials are random, memory-only and never recorded in artifacts or command argv.
Only the exact container created and verified by this invocation may be removed.
"""

import argparse
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
import traceback
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg import sql
from recovery_fixture import seed_recovery_fixture

from smartregression.adapters.bounded_process import bounded_command

PROJECT = Path(__file__).resolve().parents[2]


def docker(*args: str, timeout: int = 30, env=None) -> bytes:
    return bounded_command(["docker", *args], timeout, 8 * 1024 * 1024, env=env, merge_stderr=False)


def connect(context, *, database="smartregression_kh_test"):
    return psycopg.connect(
        host="127.0.0.1",
        port=context["port"],
        user="postgres",
        password=context["admin_password"],
        dbname=database,
        connect_timeout=3,
        sslmode="disable",
        autocommit=True,
    )


def snapshot_rows(connection):
    result = {}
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
        "alembic_version",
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
        "web_architecture_consents",
        "web_scenarios",
        "web_reporting_views",
        "web_assistant_threads",
        "web_assistant_messages",
        "web_repo_watches",
        "web_change_notifications",
        "web_github_deliveries",
    ):
        rows = connection.execute(
            sql.SQL("SELECT row_to_json(t)::text FROM smartregression.{} t").format(
                sql.Identifier(name)
            )
        ).fetchall()
        result[name] = sorted(row[0] for row in rows)
    return result


def lexical_probe(settings, artifact_root, source_root, record):
    """Reopen source/artifacts/SQL and search the owned fixture through real code."""
    from smartregression.adapters.git_local import LocalGit
    from smartregression.adapters.storage.connection import database_engine
    from smartregression.adapters.storage.index_artifacts import IndexArtifactFiles
    from smartregression.adapters.storage.index_store import PostgresIndexStore
    from smartregression.application.index_sources import acquire_index_snapshot
    from smartregression.application.retrieval import PublishedLexicalIndex
    from smartregression.application.snapshots import RepositoryAuthorization
    from smartregression.core.retrieval.lexical import search_lexical

    source = LocalGit(source_root)
    authorization = RepositoryAuthorization(record.key.repository_id, source_root)
    snapshot = acquire_index_snapshot(
        source,
        authorization=authorization,
        repository_id=record.key.repository_id,
        commit=record.key.commit,
    )
    with database_engine(settings) as engine:
        index = PublishedLexicalIndex(
            source,
            authorization=authorization,
            store=PostgresIndexStore(engine),
            artifacts=IndexArtifactFiles(artifact_root, source_repository=source_root),
        )
        plan = index.load(snapshot, record.configuration)
        assert plan is not None and plan.manifest == record.manifest
        result = search_lexical(plan, snapshot, terms=("value",))
        assert result.status == "completed" and len(result.data.items) == 1
        assert result.data.items[0].path == "src/recovery.py"
        return result.model_dump_json()


def execute():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--pytest-filter", help="Diagnostic -k expression; omitting runs the full suite"
    )
    parser.add_argument(
        "--pytest-timeout-seconds",
        type=int,
        choices=(600, 1200),
        default=600,
        help="Whole verification campaign deadline only; does not change workload timeouts",
    )
    args = parser.parse_args()
    nonce = uuid4().hex
    output = PROJECT / "var" / ("storage-verification-" + nonce)
    if any(path.is_symlink() or path.is_junction() for path in (output, *output.parents)):
        raise ValueError("unsafe_storage_test_output")
    output.mkdir(parents=True, exist_ok=False)
    image = json.loads((PROJECT / "scripts/storage/postgres-image.json").read_text())[
        "linux_amd64_image"
    ]
    evidence = {
        "scope": "dedicated_owned_postgresql_fixture",
        "image": image,
        "started_at": datetime.now(UTC).isoformat(),
        "checks": {},
        "passed": False,
    }
    context = {
        "nonce": nonce,
        "admin_password": secrets.token_urlsafe(32),
        "migration_password": secrets.token_urlsafe(32),
        "runtime_password": secrets.token_urlsafe(32),
    }
    container = None
    try:
        docker("pull", image, timeout=300)
        env = dict(os.environ, POSTGRES_PASSWORD=context["admin_password"])
        container = (
            docker(
                "run",
                "-d",
                "--name",
                "smartregression-kh-storage-" + nonce,
                "--label",
                "smartregression.kh-storage-test=" + nonce,
                "--publish",
                "127.0.0.1::5432",
                "--cpus=1",
                "--memory=512m",
                "--pids-limit=128",
                "--env",
                "POSTGRES_PASSWORD",
                "--env",
                "POSTGRES_DB=smartregression_kh_test",
                image,
                env=env,
            )
            .decode()
            .strip()
        )
        context["container_id"] = container
        # Docker Desktop may return an empty binding immediately after create.
        # Wait only for this exact owned container, never select another instance.
        binding_deadline = time.monotonic() + 30
        while True:
            ports = json.loads(
                docker("inspect", "--format", "{{json .NetworkSettings.Ports}}", container)
            )
            bindings = ports.get("5432/tcp") or []
            if bindings:
                assert len(bindings) == 1 and bindings[0]["HostIp"] == "127.0.0.1"
                context["port"] = int(bindings[0]["HostPort"])
                break
            if time.monotonic() > binding_deadline:
                raise RuntimeError("postgresql_fixture_not_ready")
            time.sleep(0.25)
        evidence["container_id"] = container
        evidence["image_id"] = (
            docker("inspect", "--format", "{{.Image}}", container).decode().strip()
        )
        ready = False
        for _ in range(40):
            try:
                with connect(context) as connection:
                    evidence["postgresql_version"] = connection.execute(
                        "SELECT version()"
                    ).fetchone()[0]
                    assert (
                        int(connection.execute("SHOW server_version_num").fetchone()[0]) // 10000
                        == 17
                    )
                    ready = True
                    break
            except psycopg.OperationalError as error:
                message = str(error).lower()
                # Record a bounded category, never a connection string/password.
                evidence["readiness_error"] = (
                    "authentication_failed"
                    if "authentication failed" in message
                    else "connection_refused"
                    if "refused" in message
                    else "database_starting"
                    if "starting up" in message
                    else "connection_timeout"
                    if "timeout" in message
                    else "connection_unavailable"
                )
                time.sleep(0.5)
        if not ready:
            state = json.loads(docker("inspect", "--format", "{{json .State}}", container))
            evidence["fixture_state"] = {
                name: state.get(name) for name in ("Running", "ExitCode", "OOMKilled", "Status")
            }
            raise RuntimeError("postgresql_fixture_not_ready")
        with connect(context) as connection:
            for role, password in (
                ("smartregression_migrator", context["migration_password"]),
                ("smartregression_runtime", context["runtime_password"]),
            ):
                connection.execute(
                    sql.SQL(
                        "CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE"
                    ).format(sql.Identifier(role), sql.Literal(password))
                )
            connection.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
            connection.execute(
                "GRANT CREATE ON DATABASE smartregression_kh_test TO smartregression_migrator"
            )
            for name in (
                "smartregression_kh_failure",
                "smartregression_kh_restore",
                "smartregression_kh_fresh",
                "smartregression_kh_legacy",
            ):
                connection.execute(
                    sql.SQL("CREATE DATABASE {} OWNER smartregression_migrator").format(
                        sql.Identifier(name)
                    )
                )
        with connect(context, database="smartregression_kh_fresh") as connection:
            connection.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        test_env = dict(
            os.environ,
            SMARTREGRESSION_KH_TEST_CONTEXT=json.dumps(context),
            PYTHONPATH=str(PROJECT / "backend/src"),
        )
        # Keep Git templates below MAX_PATH; use an invocation-owned short workspace.
        index_root = PROJECT / "var" / ("x-" + nonce)
        index_root.mkdir()
        test_env["SMARTREGRESSION_INDEX_TEST_ROOT"] = str(index_root)
        evidence["index_test_workspace"] = str(index_root)
        # This suite now includes both real candidate CLI collections in addition
        # to storage tests. Bound the whole campaign separately from each runner's
        # unchanged 60s deadline and the database statement/lock timeouts.
        evidence["checks"]["postgresql_pytest_timeout_seconds"] = args.pytest_timeout_seconds
        evidence["pytest_filter"] = args.pytest_filter
        test = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "backend/tests/integration/storage",
                "-q",
                "--tb=line",
                "-p",
                "no:cacheprovider",
                "--junitxml",
                str(output / "postgresql-tests.xml"),
                "--basetemp",
                str(index_root / "t"),
                *(["-k", args.pytest_filter] if args.pytest_filter else []),
            ],
            cwd=PROJECT,
            env=test_env,
            timeout=args.pytest_timeout_seconds,
            check=False,
        )
        evidence["checks"]["postgresql_pytest_exit"] = test.returncode
        if test.returncode:
            raise RuntimeError("postgresql_integration_failed")
        # Fresh-at-head is separate from the populated M001 -> M002 upgrade exercised by pytest.
        from alembic import command
        from alembic.config import Config
        from sqlalchemy.engine import URL

        from smartregression.adapters.storage.config import DatabaseSettings
        from smartregression.adapters.storage.connection import database_engine

        settings = DatabaseSettings(
            URL.create(
                "postgresql+psycopg",
                username="smartregression_migrator",
                password=context["migration_password"],
                host="127.0.0.1",
                port=context["port"],
                database="smartregression_kh_fresh",
                query={"sslmode": "disable"},
            ),
            allow_loopback_test=True,
        )
        config = Config(str(PROJECT / "alembic.ini"))
        config.attributes["migration_settings"] = settings
        command.upgrade(config, "head")
        evidence["checks"]["fresh_head"] = True
        artifact_root = output / "artifacts"
        with database_engine(settings) as engine, engine.begin() as connection:
            descriptor = seed_recovery_fixture(connection, artifact_root)
        from smartregression.application.index_store import decode_index_record

        original_record = decode_index_record(descriptor["index_record"])
        probe = lexical_probe(
            settings, artifact_root, output / "recovery-index-source", original_record
        )
        with connect(context, database="smartregression_kh_fresh") as connection:
            before_restart = snapshot_rows(connection)
        # Quiescent owned fixture only: prove database process restart, not merely
        # construction of another adapter over the same live connection.
        labels = json.loads(docker("inspect", "--format", "{{json .Config.Labels}}", container))
        if labels.get("smartregression.kh-storage-test") != nonce:
            raise RuntimeError("container_ownership_mismatch")
        docker("restart", container, timeout=30)
        # Docker Desktop can reassign ephemeral published ports on restart.
        binding_deadline = time.monotonic() + 30
        while True:
            bindings = (
                json.loads(
                    docker("inspect", "--format", "{{json .NetworkSettings.Ports}}", container)
                ).get("5432/tcp")
                or []
            )
            # Docker Desktop restart may briefly report no published mapping.
            # Reject any non-loopback mapping; never connect until one mapping is ready.
            if any(binding["HostIp"] != "127.0.0.1" for binding in bindings):
                raise RuntimeError("unsafe_fixture_port_binding")
            if len(bindings) == 1:
                break
            if time.monotonic() >= binding_deadline:
                raise RuntimeError("fixture_port_binding_not_ready")
            time.sleep(0.2)
        context["port"] = int(bindings[0]["HostPort"])
        settings = replace(settings, url=settings.url.set(port=context["port"]))
        deadline = time.monotonic() + 30
        while True:
            try:
                with connect(context, database="smartregression_kh_fresh") as connection:
                    assert connection.execute("SELECT 1").fetchone() == (1,)
                    assert snapshot_rows(connection) == before_restart
                break
            except psycopg.OperationalError:
                if time.monotonic() >= deadline:
                    raise RuntimeError("postgresql_fixture_not_ready") from None
                time.sleep(0.5)
        evidence["checks"]["postgresql_restart_exact_rows"] = True
        assert (
            lexical_probe(
                settings, artifact_root, output / "recovery-index-source", original_record
            )
            == probe
        )
        evidence["checks"]["actual_lexical_query_after_postgresql_restart"] = True
        # No writers are active now. Back up this complete metadata+artifact fixture,
        # not the intentionally incomplete negative constraint-test rows.
        dump = docker(
            "exec",
            container,
            "pg_dump",
            "-U",
            "postgres",
            "-d",
            "smartregression_kh_fresh",
            "--schema=smartregression",
            "--format=custom",
            "--no-owner",
            "--no-acl",
        )
        (output / "foundation.dump").write_bytes(dump)
        restore = subprocess.run(
            [
                "docker",
                "exec",
                "-i",
                container,
                "pg_restore",
                "-U",
                "postgres",
                "-d",
                "smartregression_kh_restore",
                "--exit-on-error",
                "--no-owner",
                "--no-acl",
            ],
            input=dump,
            capture_output=True,
            timeout=60,
            check=False,
        )
        if restore.returncode:
            raise RuntimeError("restore_failed")
        with (
            connect(context, database="smartregression_kh_fresh") as original,
            connect(context, database="smartregression_kh_restore") as restored,
        ):
            assert snapshot_rows(original) == snapshot_rows(restored)
        evidence["checks"]["backup_restore_exact_rows"] = True
        restored_root = output / "restored-artifacts"
        shutil.copytree(artifact_root, restored_root)
        restored_bytes = (restored_root / descriptor["storage_key"]).read_bytes()
        assert len(restored_bytes) == descriptor["size_bytes"]
        assert hashlib.sha256(restored_bytes).hexdigest() == descriptor["sha256"]
        with connect(context, database="smartregression_kh_restore") as restored:
            row = restored.execute(
                "SELECT storage_key,sha256,size_bytes FROM smartregression.artifacts"
            ).fetchone()
            assert row == (
                descriptor["storage_key"],
                descriptor["sha256"],
                descriptor["size_bytes"],
            )
            from smartregression.application.evidence_store import decode_evidence
            from smartregression.contracts.stages import RunIdentity

            bundle_row = restored.execute(
                "SELECT payload,bundle_format,payload_sha256 FROM smartregression.evidence_bundles"
            ).fetchone()
            restored_bundle = decode_evidence(
                *bundle_row, RunIdentity.model_validate(descriptor["evidence_identity"])
            )
            assert restored_bundle.identity.run_id == "recovery-run"
        evidence["checks"]["evidence_restore_decode_and_identity"] = True
        from smartregression.adapters.storage.index_artifacts import IndexArtifactFiles
        from smartregression.adapters.storage.index_store import BoundIndexStore

        restored_settings = DatabaseSettings(
            URL.create(
                "postgresql+psycopg",
                username="postgres",
                password=context["admin_password"],
                host="127.0.0.1",
                port=context["port"],
                database="smartregression_kh_restore",
                query={"sslmode": "disable"},
            ),
            allow_loopback_test=True,
        )
        with database_engine(restored_settings) as engine, engine.begin() as connection:
            restored_index = BoundIndexStore(connection).load(original_record.key)
            assert restored_index.state == "ready" and restored_index.record == original_record
        restored_index_files = IndexArtifactFiles(
            restored_root,
            source_repository=output / "recovery-index-source",
        )
        assert hashlib.sha256(restored_index_files.read(original_record)).hexdigest() == (
            original_record.artifact_sha256
        )
        evidence["checks"]["index_metadata_chunks_artifact_restore"] = True
        assert (
            lexical_probe(
                restored_settings, restored_root, output / "recovery-index-source", original_record
            )
            == probe
        )
        evidence["checks"]["actual_lexical_query_after_restore"] = True
        evidence["checks"]["artifact_restore_digest_and_catalog"] = True
        evidence["backup_sha256"] = hashlib.sha256(dump).hexdigest()
        with database_engine(restored_settings) as engine, engine.connect() as connection:
            evidence["checks"]["revision_head"] = connection.exec_driver_sql(
                "SELECT version_num FROM smartregression.alembic_version"
            ).scalar_one()
        evidence["passed"] = True
    except subprocess.TimeoutExpired:
        evidence["error_code"] = "storage_verification_timeout"
    except Exception as exc:
        # Do not echo SQL, credentials or exception chains at this operator boundary.
        safe = {"postgresql_fixture_not_ready", "postgresql_integration_failed", "restore_failed"}
        evidence["error_code"] = str(exc) if str(exc) in safe else "storage_verification_failed"
        evidence["exception_type"] = type(exc).__name__
        evidence["trace_locations"] = [
            {"file": Path(frame.filename).name, "line": frame.lineno, "function": frame.name}
            for frame in traceback.extract_tb(exc.__traceback__)
        ]
    finally:
        if container is not None:
            try:
                labels = json.loads(
                    docker("inspect", "--format", "{{json .Config.Labels}}", container)
                )
                if labels.get("smartregression.kh-storage-test") != nonce:
                    raise RuntimeError("container_ownership_mismatch")
                docker("rm", "-f", "-v", container)
                evidence["checks"]["owned_container_removed"] = True
            except Exception:
                evidence["passed"] = False
                evidence["error_code"] = "storage_test_cleanup_failed"
        evidence["finished_at"] = datetime.now(UTC).isoformat()
        (output / "evidence.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
        print(json.dumps({"passed": evidence["passed"], "evidence": str(output / "evidence.json")}))
    return 0 if evidence["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(execute())
