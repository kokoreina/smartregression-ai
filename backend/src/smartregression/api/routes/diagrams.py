"""Three owner-scoped diagram modes with separate, backwards-compatible view state."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Request

from smartregression.api.project_dependencies import product_csrf, project_access, verified_owner
from smartregression.application.auth import AuthFailure, User
from smartregression.application.diagrams import DiagramService
from smartregression.contracts.diagrams import (
    DiagramDocument,
    DiagramMode,
    DiagramQuery,
    DiagramState,
    DiagramStateInput,
)
from smartregression.contracts.project_chat import DirectoryPage
from smartregression.core.collaboration import ProjectAccess

Owner = Annotated[User, Depends(verified_owner)]
Access = Annotated[ProjectAccess, Depends(project_access)]
Commit = Annotated[str, Path(pattern="^[0-9a-f]{40}$")]


def service(request: Request) -> DiagramService:
    value = getattr(request.app.state, "diagram_service", None)
    if value is None:
        raise AuthFailure("diagram_unavailable", 503)
    return value


Service = Annotated[DiagramService, Depends(service)]


def diagram_router() -> APIRouter:
    router = APIRouter(prefix="/api/v1/projects/{project_id}/diagrams", tags=["diagrams"])

    @router.get("/{commit}/directory", response_model=DirectoryPage)
    def directory(
        project_id: UUID,
        commit: Commit,
        request: Request,
        access: Access,
        diagrams: Service,
        path: str = "",
        search: str = "",
        cursor: int = 0,
        limit: int = 48,
        hidden: bool = False,
    ):
        from smartregression.contracts.repository import RepositoryTree
        from smartregression.core.directory import directory_page

        diagrams.projects.get(access.owner_id, str(project_id))
        if cursor < 0 or not 1 <= limit <= 100 or len(search) > 120:
            raise AuthFailure("invalid_request", 422)
        architecture = getattr(request.app.state, "system_architecture_service", None)
        record = (
            architecture.store.records(
                access.owner_id,
                str(project_id),
                commit,
                "web_architecture_sources",
                key=".system-manifest",
            ).get(".system-manifest")
            if architecture
            else None
        )
        tree = (
            RepositoryTree.model_validate(record["tree"])
            if record
            else diagrams.projects.tree(access.owner_id, str(project_id), commit)
        )
        try:
            return directory_page(
                tree,
                path,
                search,
                cursor,
                limit,
                hidden,
                complete=record.get("complete", True) if record else True,
            )
        except ValueError:
            raise AuthFailure("unknown_focus_path", 422) from None

    @router.post("/{commit}", response_model=DiagramDocument, dependencies=[Depends(product_csrf)])
    def build(
        project_id: UUID, commit: Commit, body: DiagramQuery, access: Access, diagrams: Service
    ):
        return diagrams.build(access.owner_id, str(project_id), commit, body)

    @router.get("/{commit}/state/{mode}", response_model=DiagramState | None)
    def state(
        project_id: UUID, commit: Commit, mode: DiagramMode, access: Access, diagrams: Service
    ):
        return diagrams.state(access.owner_id, str(project_id), commit, mode)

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
