"""Three owner-scoped diagram modes with separate, backwards-compatible view state."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Request

from smartregression.api.project_dependencies import product_csrf, verified_owner
from smartregression.application.auth import AuthFailure, User
from smartregression.application.diagrams import DiagramService
from smartregression.contracts.diagrams import (
    DiagramDocument,
    DiagramMode,
    DiagramQuery,
    DiagramState,
    DiagramStateInput,
)

Owner = Annotated[User, Depends(verified_owner)]
Commit = Annotated[str, Path(pattern="^[0-9a-f]{40}$")]


def service(request: Request) -> DiagramService:
    value = getattr(request.app.state, "diagram_service", None)
    if value is None:
        raise AuthFailure("diagram_unavailable", 503)
    return value


Service = Annotated[DiagramService, Depends(service)]


def diagram_router() -> APIRouter:
    router = APIRouter(prefix="/api/v1/projects/{project_id}/diagrams", tags=["diagrams"])

    @router.post("/{commit}", response_model=DiagramDocument, dependencies=[Depends(product_csrf)])
    def build(project_id: UUID, commit: Commit, body: DiagramQuery, user: Owner, diagrams: Service):
        return diagrams.build(user.id, str(project_id), commit, body)

    @router.get("/{commit}/state/{mode}", response_model=DiagramState | None)
    def state(project_id: UUID, commit: Commit, mode: DiagramMode, user: Owner, diagrams: Service):
        return diagrams.state(user.id, str(project_id), commit, mode)

    @router.put(
        "/{commit}/state/{mode}", response_model=DiagramState, dependencies=[Depends(product_csrf)]
    )
    def save_state(
        project_id: UUID,
        commit: Commit,
        mode: DiagramMode,
        body: DiagramStateInput,
        user: Owner,
        diagrams: Service,
    ):
        if body.query.mode != mode:
            raise AuthFailure("diagram_identity_mismatch", 422)
        return diagrams.save_state(user.id, str(project_id), commit, body)

    return router
