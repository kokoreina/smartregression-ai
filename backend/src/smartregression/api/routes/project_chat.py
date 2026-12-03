"""Verified, CSRF-protected project conversations v2."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response

from smartregression.api.project_dependencies import product_csrf, verified_owner
from smartregression.application.auth import AuthFailure, User
from smartregression.contracts.architecture_system import SystemJob, SystemJobInput
from smartregression.contracts.project_chat import (
    ChatConsentInput,
    ChatConsentPreview,
    ChatContext,
    ChatMessage,
    ChatSend,
    ChatThread,
    ChatThreadInput,
)

Owner = Annotated[User, Depends(verified_owner)]


def service(request: Request):
    value = getattr(request.app.state, "project_chat_service", None)
    if value is None:
        raise AuthFailure("assistant_unavailable", 503)
    return value


Service = Annotated[object, Depends(service)]


def project_chat_router():
    router = APIRouter(prefix="/api/v1/projects/{project_id}/assistant/v2", tags=["project chat"])

    @router.get("/context", response_model=ChatContext)
    def context(
        project_id: UUID,
        user: Owner,
        chat: Service,
        commit: str | None = Query(None, pattern="^[a-f0-9]{40}$"),
    ):
        return chat.context(user.id, str(project_id), commit)

    @router.post(
        "/prepare", response_model=SystemJob, status_code=202, dependencies=[Depends(product_csrf)]
    )
    def prepare(
        project_id: UUID, body: SystemJobInput, user: Owner, chat: Service, tasks: BackgroundTasks
    ):
        job, created = chat.prepare(user.id, str(project_id), body)
        if created:
            tasks.add_task(chat.architecture.execute, user.id, str(project_id), str(job.id))
        return job

    @router.get("/threads", response_model=list[ChatThread])
    def threads(project_id: UUID, user: Owner, chat: Service):
        values = chat.store.threads(user.id, str(project_id))
        if chat.legacy:
            values += [
                ChatThread(
                    id=t.id,
                    commit=t.commit,
                    title=t.title,
                    created_at=t.created_at.isoformat(),
                    legacy=True,
                )
                for t in chat.legacy.store.threads(user.id, str(project_id))
            ]
        return sorted(values, key=lambda t: (t.created_at, str(t.id)), reverse=True)[:100]

    @router.post("/threads", response_model=ChatThread, dependencies=[Depends(product_csrf)])
    def thread(project_id: UUID, body: ChatThreadInput, user: Owner, chat: Service):
        return chat.create_thread(user.id, str(project_id), body)

    @router.get("/threads/{thread_id}/messages", response_model=list[ChatMessage])
    def messages(project_id: UUID, thread_id: UUID, user: Owner, chat: Service):
        return chat.store.messages(user.id, str(project_id), str(thread_id))

    @router.post(
        "/threads/{thread_id}/messages",
        response_model=ChatMessage,
        dependencies=[Depends(product_csrf)],
    )
    def send(
        project_id: UUID,
        thread_id: UUID,
        body: ChatSend,
        user: Owner,
        chat: Service,
        tasks: BackgroundTasks,
    ):
        message, execution = chat.send(user.id, str(project_id), str(thread_id), body)
        if execution:
            tasks.add_task(chat.execute, *execution)
        return message

    @router.post(
        "/consent-preview", response_model=ChatConsentPreview, dependencies=[Depends(product_csrf)]
    )
    def preview(project_id: UUID, body: ChatThreadInput, user: Owner, chat: Service):
        return chat.preview(user.id, str(project_id), body.commit)

    @router.post(
        "/consents", response_model=ChatConsentPreview, dependencies=[Depends(product_csrf)]
    )
    def grant(project_id: UUID, body: ChatConsentInput, user: Owner, chat: Service):
        return chat.grant(user.id, str(project_id), body)

    @router.delete("/consents/{consent_id}", status_code=204, dependencies=[Depends(product_csrf)])
    def revoke(project_id: UUID, consent_id: UUID, user: Owner, chat: Service):
        chat.store.revoke(user.id, str(project_id), str(consent_id))
        return Response(status_code=204)

    return router
