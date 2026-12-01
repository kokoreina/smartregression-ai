"""Session/owner boundary around shared public metadata, never shared source."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response

from smartregression.api.project_dependencies import product_csrf, verified_owner
from smartregression.application.auth import AuthFailure, User
from smartregression.contracts.repository_sync import RepositorySyncStatus

Owner = Annotated[User, Depends(verified_owner)]


def repository_sync_router():
    router = APIRouter(
        prefix="/api/v1/projects/{project_id}/repository-sync", tags=["repository metadata"]
    )

    def owned(request, user, identity):
        project = request.app.state.project_service.get(user.id, str(identity))
        sync = getattr(request.app.state.project_service, "repository_sync", None)
        if sync is None:
            raise AuthFailure("repository_sync_unavailable", 503)
        return project, sync

    @router.get("", response_model=RepositorySyncStatus)
    def status(project_id: UUID, request: Request, user: Owner):
        project, sync = owned(request, user, project_id)
        return sync.status(project, user.id)

    @router.post(
        "/check", response_model=RepositorySyncStatus, dependencies=[Depends(product_csrf)]
    )
    def check(
        project_id: UUID, request: Request, user: Owner, tasks: BackgroundTasks, response: Response
    ):
        project, sync = owned(request, user, project_id)
        job, _ = sync.request(project)
        if job["status"] in {"queued", "running"}:
            response.status_code = 202
            if job["status"] == "queued":
                tasks.add_task(sync.process_once, str(job["id"]))
        return sync.status(project, user.id)

    return router
