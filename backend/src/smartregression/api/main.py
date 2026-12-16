"""API composition root. Demo data is a static frontend fixture, not an API result."""

import os
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from smartregression.api.routes.health import router
from smartregression.application.auth import AuthFailure, AuthService
from smartregression.application.explorer import ExplorerService
from smartregression.application.notes import NoteService
from smartregression.application.projects import ProjectService
from smartregression.application.repository_analysis import RepositoryService
from smartregression.application.run_store import RunStorageError
from smartregression.application.scenarios import ScenarioService
from smartregression.application.web_ai import WebAiService
from smartregression.application.web_runs import WebRunService
from smartregression.auth_config import AuthSettings
from smartregression.contracts.auth import AuthErrorResponse, WebCapabilities
from smartregression.contracts.models import ErrorResponse


def create_app(
    *,
    repository_service: RepositoryService | None = None,
    auth_service: AuthService | None = None,
    auth_settings: AuthSettings | None = None,
    project_service: ProjectService | None = None,
    web_run_service: WebRunService | None = None,
    web_ai_service: WebAiService | None = None,
    explorer_service: ExplorerService | None = None,
    note_service: NoteService | None = None,
    scenario_service: ScenarioService | None = None,
    reporting_service=None,
    repo_assistant_service=None,
    diagram_service=None,
    repository_job_service=None,
    system_architecture_service=None,
    project_chat_service=None,
    collaboration_service=None,
    mode: str | None = None,
) -> FastAPI:
    from smartregression.api.routes.architecture_system import architecture_system_router
    from smartregression.api.routes.auth import auth_router
    from smartregression.api.routes.chatbot import chatbot_router
    from smartregression.api.routes.collaboration import collaboration_router
    from smartregression.api.routes.diagrams import diagram_router
    from smartregression.api.routes.explorer import explorer_router
    from smartregression.api.routes.notes import note_router
    from smartregression.api.routes.project_chat import project_chat_router
    from smartregression.api.routes.projects import project_router
    from smartregression.api.routes.repo_assistant import (
        github_webhook_router,
        repo_assistant_router,
    )
    from smartregression.api.routes.repositories import repository_router
    from smartregression.api.routes.repository_jobs import repository_job_router
    from smartregression.api.routes.repository_sync import repository_sync_router
    from smartregression.api.routes.scenarios import scenario_router
    from smartregression.api.routes.web_ai import web_ai_router
    from smartregression.api.routes.web_exports import export_router
    from smartregression.api.routes.web_reporting import reporting_router
    from smartregression.api.routes.web_runs import web_run_router
    from smartregression.composition import repository_web_service

    selected_mode = mode or os.environ.get("SMARTREGRESSION_WEB_MODE", "local-demo")
    if selected_mode not in {"local-demo", "product"}:
        raise ValueError("invalid_web_mode")

    @asynccontextmanager
    async def lifespan(app):
        if auth_service is not None:
            yield
            return
        from contextlib import ExitStack

        from smartregression.composition import account_service

        with ExitStack() as stack:
            configured = account_service(stack, required=selected_mode == "product")
            if configured:
                app.state.auth_service, app.state.auth_settings = configured
                from smartregression.composition import (
                    acquire_product_cluster_lease,
                    durable_run_service,
                    personal_project_service,
                    product_ai_service,
                    product_explorer_service,
                    product_note_service,
                    product_scenario_service,
                )

                cold_start, finish_cluster_startup = acquire_product_cluster_lease(stack)
                app.state.project_service = personal_project_service(app.state.auth_service)
                app.state.web_run_service = durable_run_service(
                    stack, app.state.auth_service, recover=cold_start
                )
                app.state.web_ai_service = product_ai_service(
                    app.state.auth_service, app.state.web_run_service, recover=cold_start
                )
                app.state.explorer_service = product_explorer_service(app.state.auth_service)
                from smartregression.composition import product_diagram_service

                app.state.diagram_service = product_diagram_service(
                    app.state.auth_service, app.state.project_service, app.state.explorer_service
                )
                from smartregression.composition import product_repository_job_service

                app.state.repository_job_service = product_repository_job_service(
                    app.state.auth_service,
                    app.state.project_service,
                    app.state.explorer_service,
                    app.state.web_ai_service,
                    recover=True,
                )
                from smartregression.composition import product_system_architecture_service

                app.state.system_architecture_service = product_system_architecture_service(
                    app.state.auth_service,
                    app.state.project_service,
                    app.state.web_ai_service,
                    recover=cold_start,
                )
                finish_cluster_startup()
                app.state.note_service = product_note_service(app.state.auth_service)
                app.state.scenario_service = product_scenario_service(
                    app.state.auth_service, app.state.explorer_service
                )
                from smartregression.composition import product_reporting_service

                app.state.reporting_service = product_reporting_service(app.state.auth_service)
                from smartregression.composition import product_repo_assistant_service

                app.state.repo_assistant_service = product_repo_assistant_service(
                    app.state.auth_service,
                    app.state.explorer_service,
                    app.state.project_service,
                    app.state.web_ai_service,
                )
                from smartregression.composition import product_project_chat_service

                app.state.project_chat_service = product_project_chat_service(
                    app.state.auth_service,
                    app.state.system_architecture_service,
                    app.state.project_service,
                    app.state.web_ai_service,
                    app.state.repo_assistant_service,
                )
                from smartregression.composition import product_collaboration_service

                app.state.collaboration_service = product_collaboration_service(
                    app.state.auth_service,
                    app.state.project_service,
                    app.state.repository_job_service,
                    app.state.web_ai_service,
                    system_architecture=app.state.system_architecture_service,
                )
                if getattr(app.state.project_service, "repository_sync", None) is not None:
                    app.state.project_service.repository_sync.on_new_commits = (
                        app.state.collaboration_service.publish_commit_batch
                    )
            yield

    app = FastAPI(title="SmartRegression AI", version="0.1.0", lifespan=lifespan)
    app.state.auth_service, app.state.auth_settings = auth_service, auth_settings
    app.state.project_service = project_service
    app.state.web_run_service = web_run_service
    app.state.web_ai_service = web_ai_service
    app.state.explorer_service = explorer_service
    app.state.note_service = note_service
    app.state.scenario_service = scenario_service
    app.state.reporting_service = reporting_service
    app.state.repo_assistant_service = repo_assistant_service
    app.state.diagram_service = diagram_service
    app.state.repository_job_service = repository_job_service
    app.state.system_architecture_service = system_architecture_service
    app.state.project_chat_service = project_chat_service
    app.state.collaboration_service = collaboration_service
    app.include_router(router)
    app.include_router(auth_router())
    app.include_router(chatbot_router())
    app.include_router(project_chat_router())
    app.include_router(project_router())
    app.include_router(collaboration_router())
    app.include_router(repo_assistant_router())
    app.include_router(github_webhook_router())
    app.include_router(web_run_router())
    app.include_router(web_ai_router())
    app.include_router(explorer_router())
    app.include_router(diagram_router())
    app.include_router(repository_job_router())
    app.include_router(repository_sync_router())
    app.include_router(architecture_system_router())
    app.include_router(note_router())
    app.include_router(scenario_router())
    app.include_router(reporting_router())
    app.include_router(export_router())
    if selected_mode == "local-demo":
        app.include_router(repository_router(repository_service or repository_web_service()))

    @app.get("/api/v1/capabilities", response_model=WebCapabilities)
    def capabilities():
        return WebCapabilities(local_demo=selected_mode == "local-demo")

    @app.middleware("http")
    async def bounded_request(request: Request, call_next):
        if selected_mode == "product" and request.url.path in {
            "/repositories/inspect",
            "/repositories/tree",
            "/repository-analyses",
            "/api/repositories/inspect",
            "/api/repositories/tree",
            "/api/repository-analyses",
        }:
            return JSONResponse(status_code=404, content={"code": "not_found"})
        auth_path = request.url.path.startswith("/api/v1/")
        if auth_path and request.url.path not in {
            "/api/v1/auth/google/oauth/callback",
            "/api/v1/auth/github/oauth/callback",
            "/api/v1/github/webhook",
        }:
            sec_fetch_site = request.headers.get("sec-fetch-site", "").strip().lower()
            sec_fetch_mode = request.headers.get("sec-fetch-mode", "").strip().lower()
            sec_fetch_dest = request.headers.get("sec-fetch-dest", "").strip().lower()
            if sec_fetch_site == "cross-site":
                return JSONResponse(
                    status_code=403,
                    content={
                        "code": "invalid_origin",
                        "message": "Địa chỉ mở ứng dụng không khớp cấu hình server.",
                    },
                )
            is_architecture_frame = request.method == "GET" and bool(
                re.fullmatch(
                    r"/api/v1/projects/[0-9a-f-]{36}/architecture/system/render/frame",
                    request.url.path,
                )
            )
            if sec_fetch_mode == "navigate" or sec_fetch_dest in {
                "document",
                "iframe",
                "frame",
                "object",
                "embed",
            }:
                if not (
                    is_architecture_frame
                    and sec_fetch_dest == "iframe"
                    and sec_fetch_site in {"same-origin", ""}
                ):
                    return JSONResponse(
                        status_code=403,
                        content={
                            "code": "direct_api_navigation_blocked",
                            "message": "Không cho phép mở trực tiếp đường dẫn API từ trình duyệt.",
                        },
                    )
        if request.method in {"POST", "PATCH", "PUT", "DELETE"} and (
            auth_path
            or request.url.path
            in {
                "/repositories/inspect",
                "/repositories/tree",
                "/repository-analyses",
            }
        ):
            content_type = request.headers.get("content-type", "").split(";")[0].strip()
            if request.method != "DELETE" and content_type != "application/json":
                return JSONResponse(
                    status_code=415,
                    content={"code": "json_required", "message": "Yêu cầu phải là JSON."},
                )
            size = 0
            parts = []
            async for part in request.stream():
                size += len(part)
                body_limit = (
                    8192 if request.url.path.startswith("/api/v1/auth/") or not auth_path else 65536
                )
                if "scenarios" in request.url.path.split("/"):
                    body_limit = 2 * 1024 * 1024
                if size > body_limit:
                    return JSONResponse(
                        status_code=413,
                        content={"code": "request_limit", "message": "Yêu cầu quá lớn."},
                    )
                parts.append(part)
            if request.method == "DELETE" and size > 0 and content_type != "application/json":
                return JSONResponse(
                    status_code=415,
                    content={"code": "json_required", "message": "Yêu cầu phải là JSON."},
                )
            request._body = b"".join(parts)
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        if request.url.path.startswith("/api/v1/"):
            response.headers["Cache-Control"] = "no-store"
            response.headers["Pragma"] = "no-cache"
            response.headers["Referrer-Policy"] = "no-referrer"
            response.headers["X-Content-Type-Options"] = "nosniff"
            if not 300 <= response.status_code < 400:
                response.headers.setdefault(
                    "Content-Security-Policy",
                    "default-src 'none'; frame-ancestors 'none'; "
                    "base-uri 'none'; form-action 'none'",
                )
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        if request.url.path.startswith("/api/v1/auth/"):
            errs = exc.errors()
            is_weak_pw = any(
                "weak_password" in str(e.get("msg", ""))
                or (
                    "password" in (e.get("loc") or ())
                    and e.get("type")
                    in {
                        "string_too_short",
                        "too_short",
                        "string_too_long",
                        "too_long",
                        "value_error",
                    }
                )
                for e in errs
            )
            return JSONResponse(
                status_code=422,
                content=AuthErrorResponse(
                    code="weak_password" if is_weak_pw else "invalid_request",
                    message=(
                        "Mật khẩu phải từ 8 ký tự trở lên và gồm ít nhất 1 chữ hoa, "
                        "1 chữ thường, 1 chữ số và 1 ký tự đặc biệt."
                        if is_weak_pw
                        else "Thông tin chưa hợp lệ. Kiểm tra email, mật khẩu và biểu mẫu."
                    ),
                ).model_dump(),
            )
        return JSONResponse(
            status_code=422,
            content={
                "code": "invalid_request",
                "message": "URL GitHub, commit hoặc xác nhận gửi metadata chưa hợp lệ.",
            },
        )

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        error = ErrorResponse(code=f"http_{exc.status_code}", message=str(exc.detail))
        return JSONResponse(status_code=exc.status_code, content=error.model_dump())

    @app.exception_handler(AuthFailure)
    async def auth_error(request: Request, exc: AuthFailure):
        return JSONResponse(
            status_code=exc.status,
            content=AuthErrorResponse(
                code=exc.code, message="Không thể hoàn tất yêu cầu tài khoản."
            ).model_dump(),
            headers={"Retry-After": str(exc.retry_after)} if exc.retry_after else None,
        )

    @app.exception_handler(RunStorageError)
    async def storage_error(request: Request, exc: RunStorageError):
        return JSONResponse(
            status_code=503,
            content=AuthErrorResponse(
                code="account_storage_unavailable",
                message="Dịch vụ tài khoản tạm thời không khả dụng.",
            ).model_dump(),
        )

    return app


app = create_app()
