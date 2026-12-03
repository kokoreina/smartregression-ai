"""Disposable local browser fixture: real PostgreSQL + SMTP, synthetic GitHub input.

Uses only the previously labelled development container. Creates its own random DB
and runtime role, never migrates the user's database. Inbox endpoint exists only
in this test entrypoint, bound to loopback. Never expose this fixture publicly.
"""

import json
import mimetypes
import os
import re
import smtplib
import subprocess
from contextlib import ExitStack, contextmanager
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from pathlib import Path
from threading import Event, Thread
from uuid import uuid4

import psycopg
import uvicorn
from aiosmtpd.controller import Controller
from alembic import command
from alembic.config import Config
from fastapi import Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg import sql
from sqlalchemy import text
from sqlalchemy.engine import make_url

from smartregression.adapters.auth_security import PasswordHasher, token_hash
from smartregression.adapters.storage.analysis_store import PostgresAnalysisStore
from smartregression.adapters.storage.auth_store import PostgresAuthStore
from smartregression.adapters.storage.config import DatabaseSettings
from smartregression.adapters.storage.connection import database_engine
from smartregression.adapters.storage.project_store import PostgresProjectStore
from smartregression.adapters.storage.report_publication import ReportFiles
from smartregression.adapters.storage.web_run_store import PostgresWebRunStore
from smartregression.api.main import create_app
from smartregression.application.auth import AuthService
from smartregression.application.persistence import bundle_from_report, persist_report
from smartregression.application.projects import ProjectService
from smartregression.application.repository_analysis import RepositoryService
from smartregression.application.run_store import RunStorageError
from smartregression.application.web_runs import WebRunService
from smartregression.auth_config import AuthSettings, web_environment

ROOT = Path(__file__).resolve().parents[2]
ORIGIN = os.environ.get("SMARTREGRESSION_E2E_ORIGIN", "http://127.0.0.1:8150")
if ORIGIN not in {"http://127.0.0.1:8150", "https://localhost:8444"}:
    raise ValueError("test_origin_not_allowed")


class Inbox:
    def __init__(self):
        self.messages = []

    async def handle_DATA(self, server, session, envelope):
        message = BytesParser(policy=policy.default).parsebytes(envelope.content)
        self.messages.append({"to": str(message["To"]), "body": message.get_content()})
        return "250 accepted"


class TestSmtp:
    def send(self, email, purpose, token):
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = "test@example.com", email, purpose
        path = "verify-email" if purpose == "verify" else "reset-password"
        message.set_content(ORIGIN + "/" + path + "#token=" + token)
        with smtplib.SMTP("127.0.0.1", 8151, timeout=5) as smtp:
            smtp.send_message(message)


def main():
    from backend.tests.unit.test_repository_web import BASE, FILES, TARGET, remote

    from smartregression.adapters.parsers.javascript import parse_javascript
    from smartregression.adapters.storage.assistant_store import PostgresAssistantStore
    from smartregression.adapters.storage.explorer_store import PostgresExplorerStore
    from smartregression.adapters.storage.note_store import PostgresNoteStore
    from smartregression.adapters.storage.scenario_store import PostgresScenarioStore
    from smartregression.adapters.storage.web_ai_store import PostgresAiStore
    from smartregression.application.explorer import ExplorerService
    from smartregression.application.notes import NoteService
    from smartregression.application.repo_assistant import RepositoryAssistantService
    from smartregression.application.scenarios import ScenarioService
    from smartregression.application.web_ai import WebAiService
    from smartregression.contracts.repository import NarrativeResult, RepositoryExplanation

    FILES.update(
        {
            "README.md": b"# Example library\nThis is a library for arithmetic operations.\n",
            "payment.js": b"export function pay(){ return 1; }\n",
            "checkout.js": (
                b'import {pay} from "./payment.js";\nexport function checkout(){ return pay(); }\n'
            ),
        }
    )
    if os.environ.get("SMARTREGRESSION_E2E_SYSTEM_ARCHITECTURE") == "1":
        FILES.update(
            {
                "package.json": b'{"name":"synthetic-system","dependencies":{"reac'
                b't":"1","express":"1","mongoose":"1"}}',
                "main.jsx": b'createRoot(document.body).render(<App/>); fetch("/api/items");',
                "app.js": b'const app=express(); app.get("/api/items",handler);',
                "database.js": b"mongoose.connect(process.env.MONGODB_URI); jwt.verify(token,key);",
                "infra/production/main.tf": b'resource "aws_ecs_service" "api" { name="synthet'
                b'ic-api" }',
                "infra/dev/main.tf": b'resource "aws_lambda_function" "chat" { function'
                b'_name="synthetic-chat" }',
                "compose.yaml": b"services:\n  db:\n    image: postgres:16\n",
            }
        )
    if os.environ.get("SMARTREGRESSION_E2E_LARGE_GRAPH") == "1":
        for index in range(80):
            prefix = f'import {{run as previous}} from "./module{index - 1}.js";\n' if index else ""
            FILES[f"module{index}.js"] = (
                prefix
                + "export function run(){ return "
                + ("previous()" if index else "1")
                + "; }\n"
            ).encode()

    # Windows registry mappings can incorrectly label .js as text/plain.
    mimetypes.add_type("application/javascript", ".js")

    context = json.loads((ROOT / "var/auth/local-context.json").read_text())
    env = web_environment()
    admin_url = make_url(env["SMARTREGRESSION_MIGRATION_DATABASE_URL"])
    info = json.loads(
        subprocess.check_output(["docker", "inspect", context["container_id"]], timeout=15)
    )[0]
    binding = info["NetworkSettings"]["Ports"]["5432/tcp"]
    if (
        info["Config"]["Labels"].get("smartregression.auth-local") != context["nonce"]
        or binding != [{"HostIp": "127.0.0.1", "HostPort": str(admin_url.port)}]
        or admin_url.database != "smartregression_auth_local"
        or admin_url.host != "127.0.0.1"
    ):
        raise RuntimeError("owned_fixture_database_required")
    nonce = uuid4().hex
    name, password = "sr_e2e_" + nonce, uuid4().hex + uuid4().hex
    root = ROOT / "var/phase3-8" / name
    root.mkdir(parents=True)
    source, artifacts = root / "source", root / "reports"
    source.mkdir()
    artifacts.mkdir()
    if any(p.is_symlink() or p.is_junction() for p in (root, *root.parents)):
        raise RuntimeError("unsafe_test_workspace")
    admin = psycopg.connect(
        host=admin_url.host,
        port=admin_url.port,
        user=admin_url.username,
        password=admin_url.password,
        dbname=admin_url.database,
        autocommit=True,
    )
    created = False
    smtp = None
    metadata_stop = Event()
    metadata_thread = None
    try:
        admin.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE").format(
                sql.Identifier(name), sql.Literal(password)
            )
        )
        admin.execute(sql.SQL("CREATE DATABASE {} OWNER postgres").format(sql.Identifier(name)))
        created = True
        migration = admin_url.set(database=name)
        runtime = migration.set(username=name, password=password)
        with ExitStack() as stack:
            migrator = stack.enter_context(
                database_engine(DatabaseSettings(migration, allow_loopback_test=True))
            )
            with migrator.connect() as conn:
                cfg = Config(str(ROOT / "alembic.ini"))
                cfg.attributes["connection"] = conn
                command.upgrade(cfg, "head")
            with migrator.begin() as conn:
                conn.execute(
                    text(
                        "GRANT SELECT,INSERT,UPDATE,DELETE ON "
                        "smartregression.web_assistant_threads,"
                        "smartregression.web_assistant_messages,smartregression.web_repo_watches,"
                        "smartregression.web_change_notifications,"
                        "smartregression.web_github_deliveries TO " + '"' + name + '"'
                    )
                )
                conn.execute(
                    text(
                        'GRANT SELECT,INSERT,DELETE ON smartregression.web_reporting_views TO "'
                        + name
                        + '"'
                    )
                )
                conn.execute(text('GRANT USAGE ON SCHEMA smartregression TO "' + name + '"'))
                conn.execute(
                    text(
                        (
                            "GRANT SELECT,INSERT,UPDATE ON smartregression.web_users"
                            ",smartregression.web_sessions,smartregression.web_accou"
                            "nt_tokens,smartregression.web_rate_limits,smartregressi"
                            "on.web_projects,smartregression.web_runs,smartregressio"
                            "n.web_ai_requests,smartregression.web_notes,smartregres"
                            "sion.web_chat_threads,smartregression.web_chat_messages"
                            ",smartregression.web_chat_consents,smartregression.web_"
                            "view_states,smartregression.web_architecture_jobs,smart"
                            "regression.web_architecture_job_steps,smartregression.w"
                            "eb_repository_jobs,smartregression.web_repository_metad"
                            "ata,smartregression.web_repository_sync_checks,smartreg"
                            "ression.web_github_rate_limits,smartregression.web_diag"
                            'ram_states TO "'
                        )
                        + name
                        + '"'
                    )
                )
                conn.execute(
                    text(
                        (
                            "GRANT SELECT,INSERT ON smartregression.web_activity,sma"
                            "rtregression.repositories,smartregression.snapshots,sma"
                            "rtregression.analysis_runs,smartregression.artifacts,sm"
                            "artregression.run_reports,smartregression.evidence_bund"
                            "les,smartregression.run_stage_payloads,smartregression."
                            "web_explorer_snapshots,smartregression.web_diagrams,sma"
                            "rtregression.web_architecture_sources,smartregression.w"
                            "eb_architecture_documents,smartregression.web_architect"
                            "ure_consents,smartregression.web_chat_contexts,smartreg"
                            "ression.web_chat_threads,smartregression.web_chat_messa"
                            "ges,smartregression.web_chat_consents,smartregression.w"
                            "eb_repository_files,smartregression.web_architectures,s"
                            'martregression.web_scenarios TO "'
                        )
                        + name
                        + '"'
                    )
                )
                conn.execute(
                    text(
                        "GRANT SELECT ON smartregression.web_ai_campaigns,"
                        'smartregression.web_ai_grants TO "' + name + '"'
                    )
                )
            engine = stack.enter_context(
                database_engine(DatabaseSettings(runtime, allow_loopback_test=True))
            )
            inbox = Inbox()
            smtp = Controller(inbox, hostname="127.0.0.1", port=8151)
            smtp.start()

            synthetic_head = {"sha": TARGET, "metadata_calls": 0}

            @contextmanager
            def factory(url):
                if url != "https://github.com/owner/repo":
                    raise ValueError("synthetic_repository_only")
                value = remote(source)
                original = value._json

                def complete_tree(path):
                    result = original(path)
                    if "/git/commits/" in path:
                        result["parents"] = [{"sha": BASE}] if path.endswith(TARGET) else []
                    if path.endswith("/commits?per_page=10") or path.endswith("/commits"):
                        for item in result:
                            item["parents"] = [{"sha": BASE}] if item["sha"] == TARGET else []
                    if "/git/trees/" in path:
                        parents = {
                            str(parent).replace("\\", "/")
                            for item in result["tree"]
                            for parent in Path(item["path"]).parents
                            if str(parent) != "."
                        }
                        result["tree"].extend(
                            {"path": p, "type": "tree", "mode": "040000", "sha": "f" * 40}
                            for p in sorted(parents)
                        )
                    return result

                value._json = complete_tree
                value.resolve_branch = lambda branch: TARGET
                read_metadata = value.metadata

                def synthetic_metadata(previous=None):
                    synthetic_head["metadata_calls"] += 1
                    result = read_metadata(previous)
                    # Both commits have real synthetic source in this fixture.
                    # Switching the fixture head never contacts GitHub.
                    if synthetic_head["sha"] == BASE:
                        result["commits"] = [c for c in result["commits"] if c["sha"] == BASE]
                        result["overview"]["commits"] = [
                            c for c in result["overview"]["commits"] if c["sha"] == BASE
                        ]
                    return result

                value.metadata = synthetic_metadata
                yield value

            def publish(execution, repository):
                report = execution.report
                persist_report(
                    ReportFiles(artifacts, source_repository=repository),
                    PostgresAnalysisStore(engine, report),
                    report=report,
                    configuration=execution.configuration,
                    snapshot_manifests=execution.snapshot_manifests,
                    artifact_id=report.report_id,
                    storage_key=f"{report.identity.run_id}/{report.report_id}.json",
                    bundle=bundle_from_report(report),
                )

            repository = RepositoryService(factory, None, publisher=publish)
            auth = AuthService(PostgresAuthStore(engine), PasswordHasher(), TestSmtp(), token_hash)
            from smartregression.adapters.storage.repository_sync_store import (
                PostgresGitHubGate,
                PostgresRepositorySyncStore,
            )
            from smartregression.application.repository_sync import RepositorySyncService

            metadata_gate = PostgresGitHubGate(engine, "synthetic-e2e-no-network")
            repository_sync = RepositorySyncService(
                PostgresRepositorySyncStore(engine), factory, metadata_gate, token_configured=True
            )
            projects = ProjectService(
                PostgresProjectStore(engine),
                repository_sync.verify,
                repository.tree,
                repository_sync=repository_sync,
            )

            def poll_synthetic_metadata():
                while not metadata_stop.is_set():
                    try:
                        metadata_gate.heartbeat()
                        repository_sync.schedule()
                        repository_sync.process_once()
                    except RunStorageError:
                        # Match the production worker's bounded iteration/backoff.
                        # An overloaded disposable DB must not kill its worker.
                        pass
                    metadata_stop.wait(1)

            metadata_thread = Thread(target=poll_synthetic_metadata, daemon=True)
            metadata_thread.start()
            runs = WebRunService(PostgresWebRunStore(engine), repository.analyze)
            explorer = ExplorerService(PostgresExplorerStore(engine), factory, parse_javascript)
            from smartregression.composition import product_diagram_service

            diagrams = product_diagram_service(auth, projects, explorer)
            notes = NoteService(PostgresNoteStore(engine))
            scenarios = ScenarioService(PostgresScenarioStore(engine), explorer)
            ai = WebAiService(
                PostgresAiStore(engine),
                runs.store.report,
                lambda *args: NarrativeResult(status="failed", error_code="provider_configuration"),
            )
            from smartregression.adapters.storage.repository_job_store import (
                PostgresRepositoryJobStore,
            )
            from smartregression.application.repository_jobs import RepositoryJobService
            from smartregression.core.explorer.architecture import static_meaning

            def synthetic_architecture(preview, *_):
                # Explicit fake provider: tests never consume the user's Gemini ledger.
                return static_meaning(preview), NarrativeResult(
                    status="completed",
                    data=RepositoryExplanation(
                        summary="Synthetic fixture; no live AI call.",
                        findings=[],
                        limitations=[],
                    ),
                    model="synthetic-architecture-fixture",
                )

            repository_jobs = RepositoryJobService(
                PostgresRepositoryJobStore(engine),
                projects,
                explorer,
                factory,
                parse_javascript,
                diagrams.layout,
                ai,
                synthetic_architecture,
            )
            from smartregression.adapters.architecture_renderer import render_native
            from smartregression.adapters.architecture_syntax import capture_syntax
            from smartregression.adapters.storage.architecture_store import (
                PostgresArchitectureStore,
            )
            from smartregression.application.architecture_system import SystemArchitectureService
            from smartregression.contracts.architecture_system import SystemProposal

            def synthetic_system(*_):
                return SystemProposal(
                    introduction="Kiến trúc fixture được tổng hợp có kiểm soát; kh"
                    "ông gọi Gemini thật."
                ), NarrativeResult(
                    status="completed",
                    model="synthetic-system-fixture",
                    data=RepositoryExplanation(
                        summary="Synthetic only", findings=[], limitations=[]
                    ),
                )

            system_architecture = SystemArchitectureService(
                PostgresArchitectureStore(engine),
                projects,
                factory,
                capture_syntax,
                render_native,
                ai,
                synthetic_system,
                explorer.store,
            )
            app = create_app(
                auth_service=auth,
                auth_settings=AuthSettings(
                    ORIGIN, b"e2e-synthetic-secret-not-production" * 2, ORIGIN.startswith("http:")
                ),
                project_service=projects,
                web_run_service=runs,
                explorer_service=explorer,
                diagram_service=diagrams,
                repository_job_service=repository_jobs,
                system_architecture_service=system_architecture,
                note_service=notes,
                scenario_service=scenarios,
                web_ai_service=ai,
                repo_assistant_service=RepositoryAssistantService(
                    PostgresAssistantStore(engine), explorer, projects, factory, ai
                ),
                reporting_service=__import__(
                    "smartregression.composition", fromlist=["product_reporting_service"]
                ).product_reporting_service(auth),
                mode="product",
            )

            from smartregression.adapters.storage.project_chat_store import ProjectChatStore
            from smartregression.application.project_chat import ProjectChatService
            from smartregression.contracts.project_chat import ChatAnswer, ChatChange

            def synthetic_chat(packet, *_):
                if "kết nối" in packet.context["question"]:
                    return None, NarrativeResult(status="failed", error_code="provider_unavailable")
                value = ChatAnswer(
                    summary=("Cần bổ sung quản lý VIP và kiểm tra quyền chơi ở máy chủ."),
                    changes=[
                        ChatChange(
                            title="Gói VIP và thanh toán",
                            kind="add",
                            explanation="Lưu thời hạn VIP sau khi xác nhận thanh toán hợp lệ.",
                        ),
                        ChatChange(
                            title="Quyền truy cập trò chơi",
                            kind="add",
                            explanation="Kiểm tra quyền ở máy chủ trước khi cho phép vào trò chơi.",
                        ),
                    ],
                    flow=[
                        ("Người dùng chọn gói và thanh toán"),
                        ("Máy chủ xác nhận rồi cập nhật quyền"),
                        ("Kiểm tra quyền trước khi chơi"),
                    ],
                    next_steps=["Kiểm tra thanh toán lỗi, thông báo lặp và VIP hết hạn"],
                    limitations=["Dữ liệu kiểm thử synthetic, không gọi dịch vụ AI thật."],
                )
                return value, NarrativeResult(
                    status="completed",
                    model="synthetic-chat-only",
                    data=RepositoryExplanation(summary=value.summary, findings=[], limitations=[]),
                )

            app.state.project_chat_service = ProjectChatService(
                ProjectChatStore(engine, ai.store),
                system_architecture,
                projects,
                ai,
                synthetic_chat,
                app.state.repo_assistant_service,
            )

            @app.get("/__test__/mail")
            def mail(request: Request, email: str):
                if request.headers.get("x-test-inbox") != "synthetic-e2e-only" or not re.fullmatch(
                    r"[a-z0-9_-]+@example.com", email
                ):
                    return JSONResponse(status_code=404, content={})
                return {"messages": [m for m in inbox.messages if m["to"] == email]}

            @app.post("/__test__/grant")
            def test_grant(request: Request, email: str):
                if request.headers.get("x-test-inbox") != "synthetic-e2e-only":
                    return JSONResponse(status_code=404, content={})
                campaign = "synthetic-" + uuid4().hex
                with migrator.begin() as conn:
                    user = conn.execute(
                        text("SELECT id FROM smartregression.web_users WHERE email=:email"),
                        {"email": email},
                    ).scalar_one()
                    conn.execute(
                        text(
                            "INSERT INTO smartregression.web_ai_campaigns"
                            "(id,max_calls,cap_micro_usd) "
                            "VALUES(:id,5,100000)"
                        ),
                        {"id": campaign},
                    )
                    conn.execute(
                        text(
                            "INSERT INTO smartregression.web_ai_grants"
                            "(campaign_id,owner_id,max_calls,cap_micro_usd) "
                            "VALUES(:id,:user,5,100000)"
                        ),
                        {"id": campaign, "user": user},
                    )
                return {"synthetic_only": True}

            @app.post("/__test__/repository-head")
            def test_repository_head(request: Request, commit: str):
                if request.headers.get("x-test-inbox") != "synthetic-e2e-only" or commit not in {
                    BASE,
                    TARGET,
                }:
                    return JSONResponse(status_code=404, content={})
                synthetic_head["sha"] = commit
                with migrator.begin() as conn:
                    conn.execute(
                        text(
                            "UPDATE smartregression.web_repository_metadata SET next_check_at=now()"
                        )
                    )
                    conn.execute(
                        text(
                            "UPDATE smartregression.web_repository_sync_checks "
                            "SET created_at=now()-interval '2 minutes' "
                            "WHERE status IN ('completed','failed')"
                        )
                    )
                return {"synthetic_only": True, "commit": commit}

            @app.get("/__test__/repository-counts")
            def test_repository_counts(request: Request):
                if request.headers.get("x-test-inbox") != "synthetic-e2e-only":
                    return JSONResponse(status_code=404, content={})
                with migrator.connect() as conn:
                    counts = {
                        table: conn.execute(
                            text("SELECT count(*) FROM smartregression." + table)
                        ).scalar_one()
                        for table in ("web_repository_jobs", "web_ai_requests")
                    }
                return {**counts, "metadata_calls": synthetic_head["metadata_calls"]}

            app.mount(
                "/assets", StaticFiles(directory=ROOT / "frontend/dist/assets"), name="assets"
            )

            @app.get("/theme-init.js")
            def theme_init():
                return FileResponse(
                    ROOT / "frontend/dist/theme-init.js", media_type="application/javascript"
                )

            @app.get("/{path:path}")
            def frontend(path: str):
                if path.startswith(("api/", "__test__/")):
                    return JSONResponse(status_code=404, content={"code": "not_found"})
                return FileResponse(ROOT / "frontend/dist/index.html")

            (ROOT / "var/phase3-8/e2e-ready.json").write_text(
                json.dumps(
                    {
                        "origin": ORIGIN,
                        "scope": "synthetic GitHub; real PostgreSQL and SMTP; disposable DB",
                        "artifact_root": str(root),
                    }
                )
            )
            server = uvicorn.Server(
                uvicorn.Config(
                    app,
                    host="127.0.0.1",
                    port=8150,
                    access_log=False,
                    proxy_headers=False,
                )
            )

            @app.post("/__test__/stop")
            def stop(request: Request):
                if request.headers.get("x-test-inbox") != "synthetic-e2e-only":
                    return JSONResponse(status_code=404, content={})
                server.should_exit = True
                return {"stopping": True}

            server.run()
    finally:
        metadata_stop.set()
        if metadata_thread:
            metadata_thread.join(timeout=5)
        if smtp:
            smtp.stop()
        if created:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))
            admin.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(name)))
        admin.close()


if __name__ == "__main__":
    main()
