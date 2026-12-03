"""Session/owner boundary around shared public metadata, never shared source."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response

from smartregression.api.project_dependencies import product_csrf, project_access
from smartregression.application.auth import AuthFailure
from smartregression.contracts.repository_sync import RepositorySyncStatus
from smartregression.core.collaboration import ProjectAccess

Access = Annotated[ProjectAccess, Depends(project_access)]


def repository_sync_router():
    router = APIRouter(
        prefix="/api/v1/projects/{project_id}/repository-sync", tags=["repository metadata"]
    )

    def accessible(request, access):
        project = request.app.state.project_service.get(access.owner_id, access.project_id)
        sync = getattr(request.app.state.project_service, "repository_sync", None)
        if sync is None:
            raise AuthFailure("repository_sync_unavailable", 503)
        return project, sync

    @router.get("", response_model=RepositorySyncStatus)
    def status(project_id: UUID, request: Request, access: Access):
        project, sync = accessible(request, access)
        return sync.status(project, access.owner_id)

    @router.post(
        "/check", response_model=RepositorySyncStatus, dependencies=[Depends(product_csrf)]
    )
    def check(
        project_id: UUID,
        request: Request,
        access: Access,
        tasks: BackgroundTasks,
        response: Response,
    ):
        project, sync = accessible(request, access)
        job, _ = sync.request(project)
        if job["status"] in {"queued", "running"}:
            response.status_code = 202
            if job["status"] == "queued":
                tasks.add_task(sync.process_once, str(job["id"]))
        return sync.status(project, access.owner_id)

    return router
