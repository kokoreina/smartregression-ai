"""Verified owner/CSRF boundary for immutable system architecture and native artifacts."""

import hashlib
import hmac
import html as html_lib
import re
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request
from fastapi.responses import HTMLResponse

from smartregression.api.project_dependencies import product_csrf, project_access, verified_owner
from smartregression.application.auth import AuthFailure, User
from smartregression.contracts.architecture_system import (
    SystemArchitectureView,
    SystemContext,
    SystemGenerate,
    SystemInventory,
    SystemJob,
    SystemJobInput,
    SystemPreviewRequest,
    SystemRender,
)
from smartregression.contracts.snapshots import SourceRange
from smartregression.core.architecture_system import PROFILE
from smartregression.core.collaboration import ProjectAccess

Owner = Annotated[User, Depends(verified_owner)]
Access = Annotated[ProjectAccess, Depends(project_access)]


def _shared_render_nonce(
    request: Request,
    owner: str,
    project: str,
    commit: str,
    view: str,
    group: str | None,
    scope: str,
    revision: str | None,
) -> str | None:
    """Derive identical render nonce across all EC2 nodes using shared cluster secret."""
    auth_settings = getattr(request.app.state, "auth_settings", None)
    secret = getattr(auth_settings, "csrf_secret", None)
    if not isinstance(secret, (bytes, bytearray)) or not secret:
        return None
    payload = (
        f"arch-render:{owner}:{project}:{commit}:{view}:{group or ''}:{scope}:{revision or ''}"
    ).encode()
    return hmac.new(bytes(secret), payload, hashlib.sha256).hexdigest()[:32]


def validated_scope(commit, scope):
    try:
        return SystemPreviewRequest(commit=commit, scope=scope).scope
    except ValueError:
        raise AuthFailure("architecture_scope_invalid", 422) from None


def architecture_system_router():
    router = APIRouter(
        prefix="/api/v1/projects/{project_id}/architecture/system", tags=["system architecture"]
    )

    def owned(request, owner, project):
        request.app.state.project_service.get(owner, project)
        service = getattr(request.app.state, "system_architecture_service", None)
        if service is None:
            raise AuthFailure("architecture_unavailable", 503)
        return service

    @router.get("", response_model=SystemArchitectureView)
    def get(
        project_id: UUID,
        request: Request,
        access: Access,
        commit: str | None = Query(None, pattern=r"^[a-f0-9]{40}$"),
        scope: str = Query("", max_length=2048),
        revision: str | None = Query(None, pattern=r"^[a-f0-9]{64}$"),
    ):
        scope = validated_scope(commit or "0" * 40, scope)
        return owned(request, access.owner_id, str(project_id)).view(
            access.owner_id, str(project_id), commit, scope, revision
        )

    @router.get("/inventory", response_model=SystemInventory)
    def inventory(
        project_id: UUID,
        request: Request,
        access: Access,
        commit: str = Query(pattern=r"^[a-f0-9]{40}$"),
        scope: str = Query("", max_length=2048),
        cursor: int = Query(0, ge=0),
        limit: int = Query(25, ge=1, le=100),
    ):
        scope = validated_scope(commit, scope)
        return owned(request, access.owner_id, str(project_id)).inventory(
            access.owner_id, str(project_id), commit, scope, cursor, limit
        )

    @router.post(
        "/jobs", response_model=SystemJob, status_code=202, dependencies=[Depends(product_csrf)]
    )
    def prepare(
        project_id: UUID,
        request: Request,
        user: Owner,
        body: SystemJobInput,
        tasks: BackgroundTasks,
    ):
        service = owned(request, user.id, str(project_id))
        job, created = service.prepare(user.id, str(project_id), body)
        if created:
            tasks.add_task(service.execute, user.id, str(project_id), str(job.id))
        return job

    @router.get("/jobs/{identity}", response_model=SystemJob)
    def job(project_id: UUID, identity: UUID, request: Request, access: Access):
        result = owned(request, access.owner_id, str(project_id)).store.get(
            access.owner_id, str(project_id), str(identity)
        )
        if not result:
            raise AuthFailure("architecture_job_not_found", 404)
        return result

    @router.post(
        "/jobs/{identity}/resume",
        response_model=SystemJob,
        status_code=202,
        dependencies=[Depends(product_csrf)],
    )
    def resume(
        project_id: UUID, identity: UUID, request: Request, user: Owner, tasks: BackgroundTasks
    ):
        service = owned(request, user.id, str(project_id))
        job = service.store.get(user.id, str(project_id), str(identity))
        if not job:
            raise AuthFailure("architecture_job_not_found", 404)
        if job.status not in {"failed", "interrupted"}:
            raise AuthFailure("analysis_not_resumable", 409)
        if job.profile != PROFILE:
            raise AuthFailure("architecture_profile_changed", 409)
        tasks.add_task(service.execute, user.id, str(project_id), str(identity), resume=True)
        return job

    @router.post(
        "/context-preview", response_model=SystemContext, dependencies=[Depends(product_csrf)]
    )
    def context(project_id: UUID, request: Request, user: Owner, body: SystemPreviewRequest):
        return owned(request, user.id, str(project_id)).context(
            user.id, str(project_id), body.commit, body.scope
        )

    @router.post(
        "/generations",
        response_model=SystemJob,
        status_code=202,
        dependencies=[Depends(product_csrf)],
    )
    def generate(
        project_id: UUID,
        request: Request,
        user: Owner,
        body: SystemGenerate,
        tasks: BackgroundTasks,
    ):
        service = owned(request, user.id, str(project_id))
        job, created = service.generate(user.id, str(project_id), body)
        if created:
            tasks.add_task(service.execute, user.id, str(project_id), str(job.id))
        return job

    @router.get("/render", response_model=SystemRender)
    def render(
        project_id: UUID,
        request: Request,
        access: Access,
        commit: str = Query(pattern=r"^[a-f0-9]{40}$"),
        view: str = Query("overview", pattern=r"^[a-z0-9_-]{1,60}$"),
        group: str | None = Query(None, pattern=r"^[a-z0-9_-]{1,60}$"),
        scope: str = Query("", max_length=2048),
        revision: str | None = Query(None, pattern=r"^[a-f0-9]{64}$"),
    ):
        scope = validated_scope(commit, scope)
        nonce = _shared_render_nonce(
            request, access.owner_id, str(project_id), commit, view, group, scope, revision
        )
        return owned(request, access.owner_id, str(project_id)).render(
            access.owner_id, str(project_id), commit, view, group, scope, revision, nonce=nonce
        )

    @router.get("/render/frame", include_in_schema=False)
    def render_frame(
        project_id: UUID,
        request: Request,
        access: Access,
        commit: str = Query(pattern=r"^[a-f0-9]{40}$"),
        view: str = Query("overview", pattern=r"^[a-z0-9_-]{1,60}$"),
        group: str | None = Query(None, pattern=r"^[a-z0-9_-]{1,60}$"),
        scope: str = Query("", max_length=2048),
        revision: str | None = Query(None, pattern=r"^[a-f0-9]{64}$"),
    ):
        scope = validated_scope(commit, scope)
        nonce = _shared_render_nonce(
            request, access.owner_id, str(project_id), commit, view, group, scope, revision
        )
        rendered = owned(request, access.owner_id, str(project_id)).render(
            access.owner_id, str(project_id), commit, view, group, scope, revision, nonce=nonce
        )
        body = rendered["html"] if isinstance(rendered, dict) else rendered.html
        if not body:
            return HTMLResponse("", status_code=204)
        csp_match = re.search(
            r'<meta\s+http-equiv="Content-Security-Policy"\s+content="([^"]+)"',
            body,
            re.I,
        )
        csp_policy = (
            html_lib.unescape(csp_match.group(1))
            if csp_match
            else "default-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'"
        )
        return HTMLResponse(
            content=body,
            headers={
                "Content-Security-Policy": f"{csp_policy}; frame-ancestors 'self'",
                "X-Frame-Options": "SAMEORIGIN",
                "Cache-Control": "no-store",
            },
        )

    @router.get("/source", response_model=SourceRange)
    def source(
        project_id: UUID,
        request: Request,
        access: Access,
        commit: str = Query(pattern=r"^[a-f0-9]{40}$"),
        path: str = Query(max_length=2048),
        start: int = Query(1, ge=1),
        end: int = Query(100, ge=1),
    ):
        return owned(request, access.owner_id, str(project_id)).source(
            access.owner_id, str(project_id), commit, path, start, end
        )

    return router
