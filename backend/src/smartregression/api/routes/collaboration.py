"""Project membership, invites, personal watch paths and shared commit notifications."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request, Response

from smartregression.api.project_dependencies import product_csrf, verified_owner
from smartregression.application.auth import AuthFailure, User
from smartregression.application.collaboration import CollaborationService
from smartregression.contracts.collaboration import (
    CommitDigestAiGenerate,
    CommitDigestAiPreview,
    CommitDigestAiSummary,
    CommitImpactTeamStatus,
    CommitNotificationItem,
    CommitNotificationPage,
    ImpactAckUpdate,
    ImpactAckView,
    InviteAcceptInput,
    InviteAcceptResult,
    MemberWatchPathsUpdate,
    PendingInviteView,
    ProjectInvite,
    ProjectInviteCreate,
    ProjectInviteCreated,
    ProjectMemberGithubUpdate,
    ProjectMemberList,
    UnreadCountView,
    WatchScopeOptionsView,
)

VerifiedUser = Annotated[User, Depends(verified_owner)]
Commit = Annotated[str, Path(pattern="^[0-9a-f]{40}$")]


def service(request: Request) -> CollaborationService:
    current = getattr(request.app.state, "collaboration_service", None)
    if current is None:
        raise AuthFailure("collaboration_unavailable", 503)
    return current


Service = Annotated[CollaborationService, Depends(service)]


def collaboration_router() -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["collaboration"])

    @router.get("/projects/{project_id}/members", response_model=ProjectMemberList)
    def list_members(project_id: UUID, user: VerifiedUser, collab: Service):
        return collab.list_members(user.id, str(project_id))

    @router.post(
        "/projects/{project_id}/invites",
        response_model=ProjectInviteCreated,
        status_code=201,
        dependencies=[Depends(product_csrf)],
    )
    def create_invite(
        project_id: UUID, body: ProjectInviteCreate, user: VerifiedUser, collab: Service
    ):
        return collab.create_invite(user.id, str(project_id), body)

    @router.get("/projects/{project_id}/invites", response_model=list[ProjectInvite])
    def list_invites(project_id: UUID, user: VerifiedUser, collab: Service):
        return collab.list_invites(user.id, str(project_id))

    @router.delete(
        "/projects/{project_id}/invites/{invite_id}",
        status_code=204,
        dependencies=[Depends(product_csrf)],
    )
    def revoke_invite(project_id: UUID, invite_id: UUID, user: VerifiedUser, collab: Service):
        collab.revoke_invite(user.id, str(project_id), str(invite_id))
        return Response(status_code=204)

    @router.patch(
        "/projects/{project_id}/members/{member_id}",
        response_model=ProjectMemberList,
        dependencies=[Depends(product_csrf)],
    )
    def update_member_github(
        project_id: UUID,
        member_id: UUID,
        body: ProjectMemberGithubUpdate,
        user: VerifiedUser,
        collab: Service,
    ):
        return collab.update_member_github(
            user.id, str(project_id), str(member_id), body.github_profile
        )

    @router.delete(
        "/projects/{project_id}/members/{member_id}",
        status_code=204,
        dependencies=[Depends(product_csrf)],
    )
    def remove_member(project_id: UUID, member_id: UUID, user: VerifiedUser, collab: Service):
        collab.remove_member(user.id, str(project_id), str(member_id))
        return Response(status_code=204)

    @router.get(
        "/projects/{project_id}/members/watch-options",
        response_model=WatchScopeOptionsView,
    )
    def watch_scope_options(
        project_id: UUID, request: Request, user: VerifiedUser, collab: Service
    ):
        architecture = getattr(request.app.state, "system_architecture_service", None)
        return collab.list_watch_scope_options(
            user.id, str(project_id), system_architecture=architecture
        )

    @router.put(
        "/projects/{project_id}/members/me/watch-paths",
        response_model=MemberWatchPathsUpdate,
        dependencies=[Depends(product_csrf)],
    )
    def update_watch_paths(
        project_id: UUID, body: MemberWatchPathsUpdate, user: VerifiedUser, collab: Service
    ):
        saved = collab.update_my_watch_paths(user.id, str(project_id), body.paths)
        return MemberWatchPathsUpdate(paths=saved)

    @router.put(
        "/projects/{project_id}/members/{member_id}/watch-paths",
        response_model=MemberWatchPathsUpdate,
        dependencies=[Depends(product_csrf)],
    )
    def update_member_watch_paths(
        project_id: UUID,
        member_id: UUID,
        body: MemberWatchPathsUpdate,
        user: VerifiedUser,
        collab: Service,
    ):
        saved = collab.update_member_watch_paths(
            user.id, str(project_id), str(member_id), body.paths
        )
        return MemberWatchPathsUpdate(paths=saved)

    @router.get("/invites/pending", response_model=list[PendingInviteView])
    def pending_invites(user: VerifiedUser, collab: Service):
        return collab.list_pending_invites(user.email)

    @router.post(
        "/invites/accept",
        response_model=InviteAcceptResult,
        dependencies=[Depends(product_csrf)],
    )
    def accept_invite(body: InviteAcceptInput, user: VerifiedUser, collab: Service):
        return collab.accept_invite(user.id, user.email, body)

    @router.get("/notifications", response_model=CommitNotificationPage)
    def list_notifications(
        user: VerifiedUser,
        collab: Service,
        project_id: UUID | None = None,
        unread_only: bool = False,
        focus_only: bool = False,
        cursor: str | None = Query(None, max_length=256),
        limit: int = Query(20, ge=1, le=50),
    ):
        return collab.list_notifications(
            user.id,
            project_id=str(project_id) if project_id else None,
            unread_only=unread_only,
            focus_only=focus_only,
            cursor=cursor,
            limit=limit,
        )

    @router.get("/notifications/unread-count", response_model=UnreadCountView)
    def unread_count(user: VerifiedUser, collab: Service):
        return collab.unread_counts(user.id, user.email)

    @router.post(
        "/notifications/{notification_id}/read",
        status_code=204,
        dependencies=[Depends(product_csrf)],
    )
    def mark_read(notification_id: UUID, user: VerifiedUser, collab: Service):
        collab.mark_read(user.id, str(notification_id))
        return Response(status_code=204)

    @router.post(
        "/notifications/read-all",
        status_code=204,
        dependencies=[Depends(product_csrf)],
    )
    def mark_all_read(
        user: VerifiedUser,
        collab: Service,
        project_id: UUID | None = None,
    ):
        collab.mark_all_read(user.id, str(project_id) if project_id else None)
        return Response(status_code=204)

    @router.post(
        "/projects/{project_id}/notifications/sync-latest",
        response_model=CommitNotificationItem | None,
        dependencies=[Depends(product_csrf)],
    )
    def sync_latest(project_id: UUID, user: VerifiedUser, collab: Service):
        return collab.sync_latest_notification(user.id, str(project_id))

    @router.get(
        "/projects/{project_id}/commits/{commit}/impact-status",
        response_model=CommitImpactTeamStatus,
    )
    def commit_impact_team_status(
        project_id: UUID,
        commit: Commit,
        user: VerifiedUser,
        collab: Service,
        base: str | None = Query(None, pattern="^[0-9a-f]{40}$"),
    ):
        return collab.get_commit_impact_team_status(
            user.id, str(project_id), commit, base_commit=base
        )

    @router.put(
        "/projects/{project_id}/commits/{commit}/impact-ack",
        response_model=ImpactAckView,
        dependencies=[Depends(product_csrf)],
    )
    def set_commit_impact_ack(
        project_id: UUID,
        commit: Commit,
        body: ImpactAckUpdate,
        user: VerifiedUser,
        collab: Service,
    ):
        return collab.set_commit_impact_ack(user.id, str(project_id), commit, body)

    @router.post(
        "/projects/{project_id}/notifications/{notification_id}/ai-preview",
        response_model=CommitDigestAiPreview,
        dependencies=[Depends(product_csrf)],
    )
    def ai_preview(project_id: UUID, notification_id: UUID, user: VerifiedUser, collab: Service):
        return collab.ai_summary_preview(user.id, str(project_id), str(notification_id))

    @router.post(
        "/projects/{project_id}/notifications/{notification_id}/ai-summary",
        response_model=CommitDigestAiSummary,
        dependencies=[Depends(product_csrf)],
    )
    def ai_summary(
        project_id: UUID,
        notification_id: UUID,
        body: CommitDigestAiGenerate,
        user: VerifiedUser,
        collab: Service,
    ):
        return collab.generate_ai_summary(user.id, str(project_id), str(notification_id), body)

    return router
