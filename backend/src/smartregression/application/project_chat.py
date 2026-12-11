"""Grounded project chat using the shared architecture reader and existing AI ledger."""

import re
from collections import OrderedDict
from threading import Lock
from types import SimpleNamespace
from uuid import UUID

from smartregression.application.auth import AuthFailure
from smartregression.contracts.architecture_system import SystemJobInput
from smartregression.contracts.project_chat import ChatConsentPreview, ChatContext, ChatEvidence
from smartregression.contracts.repository import NarrativeResult
from smartregression.core.explorer.assistant_policy import admit_question
from smartregression.core.project_chat import (
    POLICY,
    build_context,
    context_identity,
    digest,
    safe_sources,
    static_impact_context,
    validate_answer,
)
from smartregression.core.retrieval.exclusions import contains_recognized_secret


class ProjectChatService:
    def __init__(self, store, architecture, projects, ai, generator, legacy=None):
        self.store, self.architecture, self.projects = store, architecture, projects
        self.ai, self.generator, self.legacy = ai, generator, legacy
        self._source_cache, self._cache_lock = OrderedDict(), Lock()

    def context(self, owner, project, commit=None):
        current = self.projects.get(owner, project)
        value = self.architecture.view(owner, project, commit)
        doc = value.document
        return ChatContext(
            commit=doc.commit if doc else commit,
            latest_commit=value.current_commit,
            ready=bool(doc and doc.readiness == "analysis"),
            partial=not doc or doc.coverage.partial,
            files_read=doc.coverage.read_files or 0 if doc else 0,
            job_id=value.job.id if value.job else None,
            archived=current.archived,
        )

    def prepare(self, owner, project, body):
        return self.architecture.prepare(owner, project, body)

    def knowledge(self, owner, project, commit):
        doc = self.architecture.store.document(owner, project, commit, historical=True)
        if not doc or doc.readiness != "analysis":
            raise AuthFailure("chat_data_not_ready", 409)
        version = self.architecture.store.source_version(owner, project, commit)
        key = owner, project, commit, version
        with self._cache_lock:
            sources = self._source_cache.get(key)
            if sources is not None:
                self._source_cache.move_to_end(key)
        if sources is None:
            records = self.architecture.store.sources(owner, project, commit)
            sources = safe_sources({p: r["source"] for p, r in records.items() if r.get("source")})
            with self._cache_lock:
                self._source_cache[key] = sources
                while len(self._source_cache) > 2:
                    self._source_cache.popitem(last=False)
        if not sources:
            raise AuthFailure("no_evidence", 422)
        signature = context_identity(
            commit,
            sources,
            doc.analyzer_version + ":" + doc.revision + ":" + getattr(self.ai, "identity", ""),
        )
        return doc, sources, signature

    def preview(self, owner, project, commit):
        _, sources, signature = self.knowledge(owner, project, commit)
        consent = self.store.consent(owner, project, commit, signature)
        self.store.context(
            owner, project, commit, signature, {p: digest(t) for p, t in sources.items()}
        )
        return ChatConsentPreview(
            commit=commit,
            context_hash=signature,
            files=sorted(sources),
            provider=getattr(self.ai, "provider_label", "AI"),
            consent_id=consent["id"] if consent else None,
            allow_source=consent["allow_source"] if consent else False,
        )

    def grant(self, owner, project, body):
        if self.projects.get(owner, project).archived:
            raise AuthFailure("project_archived", 409)
        preview = self.preview(owner, project, body.commit)
        if not body.allow_metadata:
            raise AuthFailure("metadata_egress_consent_required", 422)
        if body.context_hash != preview.context_hash:
            raise AuthFailure("chat_context_changed", 409)
        identity = self.store.grant(owner, project, body)
        return preview.model_copy(
            update={"consent_id": UUID(identity), "allow_source": body.allow_source}
        )

    def create_thread(self, owner, project, body):
        _, _, signature = self.knowledge(owner, project, body.commit)
        return self.store.create_thread(owner, project, body, signature)

    def send(self, owner, project, thread_id, body):
        if self.projects.get(owner, project).archived:
            raise AuthFailure("project_archived", 409)
        if contains_recognized_secret(body.question):
            raise AuthFailure("sensitive_question", 422)
        try:
            admit_question(body.question)
        except ValueError as error:
            raise AuthFailure(str(error), 422) from None
        thread = self.store.thread(owner, project, thread_id)
        signature = digest(body.model_dump(mode="json"))
        history = self.store.raw_messages(owner, project, thread_id)
        for old in history:
            if old["idempotency_key"] == body.idempotency_key:
                if old["input_digest"] != signature:
                    raise AuthFailure("idempotency_conflict", 409)
                return next(
                    m
                    for m in self.store.messages(owner, project, thread_id)
                    if str(m.id) == str(old["id"])
                ), None
        if len(history) >= 100:
            raise AuthFailure("message_limit", 409)
        self.store.admit_question(owner, project)
        doc, sources, knowledge_hash = self.knowledge(owner, project, thread["commit"])
        if thread["context_hash"] != knowledge_hash:
            raise AuthFailure("chat_context_changed", 409)
        consent = self.store.consent(
            owner, project, thread["commit"], knowledge_hash, str(body.consent_id)
        )
        if not consent:
            raise AuthFailure("chat_consent_required", 409)
        recent = [
            {"question": row["question"], "answer": row["answer"]}
            for row in history[-6:]
            if row["answer"]
        ]
        packet = build_context(
            thread[("commit")],
            sources,
            doc,
            body.question,
            recent,
            consent[("allow_source")],
            prechecked=True,
        )
        mentioned = (
            set(re.findall(r"[\w./-]+\.(?:py|js|jsx|ts|tsx)\b", body.question)) & sources.keys()
        )
        if self.legacy and mentioned:
            try:
                snapshot, _ = self.legacy.explorer.read(owner, project, thread["commit"])
                packet.context["static_impact"] = static_impact_context(
                    snapshot.graph, mentioned, sources.keys()
                )
            except AuthFailure as cause:
                if cause.code not in {"snapshot_not_ready", "snapshot_not_found"}:
                    raise
                packet.context["static_impact"] = {"available": False}
        if not packet.excerpts:
            raise AuthFailure("no_evidence", 422)
        proofs = [ChatEvidence.model_validate(e).model_dump() for e in packet.context["evidence"]]
        scope = {
            "chat_context_id": self.store.context(
                owner,
                project,
                thread["commit"],
                knowledge_hash,
                {p: digest(t) for p, t in sources.items()},
            ),
            "key": f"chat-v2:{thread_id}",
            "hash": digest(packet.context),
            "commit": thread["commit"],
            "config": POLICY,
            "provenance": {
                "policy_version": POLICY,
                "context_hash": knowledge_hash,
                "consent_id": str(body.consent_id),
                "evidence": proofs,
                "max_attempts": 1,
                "provider": getattr(self.ai, "provider", "gemini"),
                "requested_model": getattr(self.ai, "model", "gemini-3.8-flash"),
            },
        }
        job, created, batch, campaign = self.ai.store.reserve(
            owner,
            project,
            None,
            SimpleNamespace(action="chat", idempotency_key=body.idempotency_key),
            signature,
            scope=scope,
        )
        message_id = self.store.save_message(
            owner, project, thread_id, body, signature, str(job.id), proofs
        )
        message = next(
            m for m in self.store.messages(owner, project, thread_id) if str(m.id) == message_id
        )
        execution = (
            (
                owner,
                project,
                thread_id,
                message_id,
                str(job.id),
                batch,
                campaign,
                str(body.consent_id),
                knowledge_hash,
                packet,
            )
            if created or job.status == "queued"
            else None
        )
        return message, execution

    def execute(
        self, owner, project, thread, message, identity, batch, campaign, consent, signature, packet
    ):
        if not self.ai.store.start(owner, identity):
            return
        try:
            self.store.check_actor(owner, project)
            if self.projects.get(owner, project).archived:
                raise ValueError("project_archived")
            if not self.store.consent(owner, project, packet.context["commit"], signature, consent):
                raise ValueError("chat_consent_required")
            admit_question(packet.context["question"])
            answer, receipt = self.generator(packet, identity, batch, campaign)
            if answer:
                checked = validate_answer(answer.model_dump(), packet)
                self.store.answer(owner, project, message, checked)
        except Exception as error:
            code = (
                str(error)
                if str(error) in {"chat_consent_required", "project_archived"}
                else "provider_invalid_output"
            )
            try:
                self.store.fail(owner, project, message, code)
            except AuthFailure:
                # Deleted/revoked project stays inaccessible; accounting still completes.
                pass
            receipt = NarrativeResult(
                status="failed",
                error_code="provider_configuration"
                if code in {("chat_consent_required"), ("project_archived")}
                else ("provider_invalid_output"),
            )
        self.ai.store.finish(owner, identity, receipt)

    def prepare_input(self, commit=None):
        return SystemJobInput(
            commit=commit, idempotency_key="chat-read-" + digest([POLICY, commit])[:50]
        )
