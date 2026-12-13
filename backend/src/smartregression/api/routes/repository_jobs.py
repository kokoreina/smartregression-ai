"""Durable repository preparation and explicit semantic AI; all nested reads are owned."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Path, Query, Request

from smartregression.api.project_dependencies import product_csrf, project_access, verified_owner
from smartregression.application.auth import AuthFailure, User
from smartregression.application.repository_jobs import RepositoryJobService
from smartregression.contracts.ai_requests import AiJob
from smartregression.contracts.repository import RepositoryCommit
from smartregression.contracts.repository_jobs import (
    ArchitectureGenerate,
    ArchitecturePreview,
    ArchitectureView,
    CachedCommitImpactView,
    CommitImpact,
    CommitServiceImpactOverview,
    ImpactAiExplanation,
    ImpactAiExplanationList,
    ImpactAiGenerateRequest,
    ImpactAiPreview,
    ImpactAiPreviewRequest,
    RepositoryJob,
    RepositoryJobInput,
    RepositoryJobPage,
    ServiceDeepAiExplanation,
    ServiceDeepAiRequest,
    ServiceOverviewAiRequest,
    ServiceOverviewAiSummary,
)
from smartregression.contracts.snapshots import SnapshotRequest, SourceRange
from smartregression.core.collaboration import ProjectAccess

Owner = Annotated[User, Depends(verified_owner)]
Access = Annotated[ProjectAccess, Depends(project_access)]
Commit = Annotated[str, Path(pattern="^[0-9a-f]{40}$")]


def service(request: Request) -> RepositoryJobService:
    value = getattr(request.app.state, "repository_job_service", None)
    if value is None:
        raise AuthFailure("analysis_unavailable", 503)
    return value


Service = Annotated[RepositoryJobService, Depends(service)]


def repository_job_router():
    router = APIRouter(prefix="/api/v1/projects/{project_id}", tags=["repository preparation"])

    @router.get("/repository/commits/{commit}", response_model=RepositoryCommit)
    def commit(project_id: UUID, commit: Commit, access: Access, jobs: Service):
        return jobs.commit_info(access.owner_id, str(project_id), commit)

    @router.get("/analysis-jobs", response_model=RepositoryJobPage)
    def listing(
        project_id: UUID,
        access: Access,
        jobs: Service,
        cursor: str | None = Query(None, max_length=256),
        limit: int = Query(25, ge=1, le=100),
    ):
        return jobs.store.listing(access.owner_id, str(project_id), cursor, limit)

    @router.post(
        "/analysis-jobs",
        response_model=RepositoryJob,
        status_code=202,
        dependencies=[Depends(product_csrf)],
    )
    def create(
        project_id: UUID,
        body: RepositoryJobInput,
        access: Access,
        jobs: Service,
        tasks: BackgroundTasks,
    ):
        result, created = jobs.create(access.owner_id, str(project_id), body)
        if created:
            tasks.add_task(jobs.execute, access.owner_id, str(project_id), str(result.id))
        return result

    @router.get("/analysis-jobs/{identity}", response_model=RepositoryJob)
    def get(project_id: UUID, identity: UUID, access: Access, jobs: Service):
        return jobs.store.get(access.owner_id, str(project_id), str(identity))

    @router.get("/changes/cached", response_model=CachedCommitImpactView)
    def cached_changes(
        project_id: UUID,
        access: Access,
        jobs: Service,
        commit: str = Query(pattern="^[0-9a-f]{40}$"),
        base: str | None = Query(None, pattern="^[0-9a-f]{40}$"),
    ):
        return jobs.cached_changes(access.owner_id, str(project_id), commit, base)

    @router.get("/analysis-jobs/{identity}/impact", response_model=CommitImpact)
    def impact_result(project_id: UUID, identity: UUID, access: Access, jobs: Service):
        value = jobs.store.get(access.owner_id, str(project_id), str(identity))
        if (
            value.operation != "changes"
            or value.status not in {"completed", "partial"}
            or value.result is None
        ):
            raise AuthFailure("report_not_ready", 409)
        return CommitImpact.model_validate(value.result)

    @router.post(
        "/analysis-jobs/{identity}/resume",
        response_model=RepositoryJob,
        status_code=202,
        dependencies=[Depends(product_csrf)],
    )
    def resume(
        project_id: UUID, identity: UUID, access: Access, jobs: Service, tasks: BackgroundTasks
    ):
        result = jobs.store.resume(access.owner_id, str(project_id), str(identity))
        tasks.add_task(jobs.execute, access.owner_id, str(project_id), str(identity))
        return result

    @router.get("/architecture", response_model=ArchitectureView)
    def architecture(
        project_id: UUID,
        access: Access,
        jobs: Service,
        commit: str | None = Query(None, pattern="^[0-9a-f]{40}$"),
    ):
        return jobs.architecture(access.owner_id, str(project_id), commit)

    @router.get("/architecture/source", response_model=SourceRange)
    def source(
        project_id: UUID,
        access: Access,
        jobs: Service,
        commit: str = Query(pattern="^[0-9a-f]{40}$"),
        path: str = Query(max_length=2048),
        start: int = Query(1, ge=1),
        end: int = Query(100, ge=1),
    ):
        return jobs.source(access.owner_id, str(project_id), commit, path, start, end)

    @router.post(
        "/architecture/context-preview",
        response_model=ArchitecturePreview,
        dependencies=[Depends(product_csrf)],
    )
    def preview(project_id: UUID, body: SnapshotRequest, user: Owner, jobs: Service):
        return jobs.preview(user.id, str(project_id), body.commit)

    @router.post(
        "/architecture/generations",
        response_model=AiJob,
        status_code=202,
        dependencies=[Depends(product_csrf)],
    )
    def generate(
        project_id: UUID,
        body: ArchitectureGenerate,
        user: Owner,
        jobs: Service,
        tasks: BackgroundTasks,
    ):
        job, created, batch, campaign = jobs.generate(user.id, str(project_id), body)
        if created:
            tasks.add_task(
                jobs.execute_architecture,
                user.id,
                str(project_id),
                str(job.id),
                batch,
                campaign,
                body.commit,
            )
        return job

    @router.get("/architecture/generations/{identity}", response_model=AiJob)
    def generation(project_id: UUID, identity: UUID, user: Owner, jobs: Service):
        job = jobs.ai.store.scoped_get(user.id, str(project_id), str(identity))
        if job.action != "architecture":
            raise AuthFailure("ai_request_not_found", 404)
        return job

    @router.get("/impact-explanations", response_model=ImpactAiExplanationList)
    def list_impact_explanations(
        project_id: UUID,
        access: Access,
        jobs: Service,
        commit: str = Query(pattern="^[0-9a-f]{40}$"),
        base: str | None = Query(None, pattern="^[0-9a-f]{40}$"),
    ):
        return jobs.list_impact_explanations(access.owner_id, str(project_id), commit, base)

    @router.post(
        "/impact-explanations/preview",
        response_model=ImpactAiPreview,
        dependencies=[Depends(product_csrf)],
    )
    def preview_impact_explanation(
        project_id: UUID,
        body: ImpactAiPreviewRequest,
        access: Access,
        jobs: Service,
    ):
        if access.role != "owner":
            raise AuthFailure("project_owner_required", 403)
        return jobs.preview_impact_explanation(access.owner_id, str(project_id), body)

    @router.post(
        "/impact-explanations",
        response_model=ImpactAiExplanation,
        dependencies=[Depends(product_csrf)],
    )
    def generate_impact_explanation(
        project_id: UUID,
        body: ImpactAiGenerateRequest,
        access: Access,
        jobs: Service,
    ):
        if access.role != "owner":
            raise AuthFailure("project_owner_required", 403)
        return jobs.generate_impact_explanation(access.owner_id, str(project_id), body)

    @router.get("/changes/service-overview", response_model=CommitServiceImpactOverview)
    def service_impact_overview(
        project_id: UUID,
        request: Request,
        access: Access,
        jobs: Service,
        commit: str = Query(pattern="^[0-9a-f]{40}$"),
        base: str | None = Query(None, pattern="^[0-9a-f]{40}$"),
    ):
        architecture = getattr(request.app.state, "system_architecture_service", None)
        collaboration = getattr(request.app.state, "collaboration_service", None)
        return jobs.service_impact_overview(
            access.owner_id,
            str(project_id),
            commit,
            base,
            system_architecture=architecture,
            collaboration=collaboration,
        )

    @router.post(
        "/changes/service-overview/ai-summary",
        response_model=ServiceOverviewAiSummary,
        dependencies=[Depends(product_csrf)],
    )
    def generate_service_overview_ai(
        project_id: UUID,
        body: ServiceOverviewAiRequest,
        request: Request,
        access: Access,
        jobs: Service,
    ):
        architecture = getattr(request.app.state, "system_architecture_service", None)
        collaboration = getattr(request.app.state, "collaboration_service", None)
        return jobs.generate_service_overview_ai(
            access.owner_id,
            str(project_id),
            body,
            system_architecture=architecture,
            collaboration=collaboration,
        )

    @router.post(
        "/changes/service-overview/service-ai",
        response_model=ServiceDeepAiExplanation,
        dependencies=[Depends(product_csrf)],
    )
    def generate_service_deep_ai(
        project_id: UUID,
        body: ServiceDeepAiRequest,
        request: Request,
        access: Access,
        jobs: Service,
    ):
        architecture = getattr(request.app.state, "system_architecture_service", None)
        collaboration = getattr(request.app.state, "collaboration_service", None)
        return jobs.generate_service_deep_ai(
            access.owner_id,
            str(project_id),
            body,
            system_architecture=architecture,
            collaboration=collaboration,
        )

    return router
