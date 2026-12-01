"""Metadata checks never invoke source acquisition, analysis or an AI provider."""

import logging
from datetime import UTC, datetime, timedelta

from smartregression.application.auth import AuthFailure
from smartregression.application.repository_errors import public_repository_error
from smartregression.contracts.repository import RepositoryOverview


class RepositorySyncService:
    def __init__(self, store, source_factory, gate=None, *, token_configured=False, enabled=True):
        self.store, self.source_factory, self.gate = store, source_factory, gate
        self.token_configured = token_configured
        self.automatic = token_configured and enabled

    def status(self, project, owner=None):
        value = self.store.status(project.repository_url)
        value.paused = project.archived
        value.token_configured = self.token_configured
        value.automatic = self.automatic and not project.archived
        if owner and value.repository and value.repository.commits:
            value.prepared_commit, value.read_job = self.store.read_state(
                owner, str(project.id), value.repository.commits[0].sha
            )
        if self.gate:
            value.worker_available = self.gate.worker_alive()
            state = self.gate.state()
            if state.get("error_code") == "github_authentication_failed":
                value.error_code = "github_authentication_failed"
            if state.get("blocked_until") and state["blocked_until"] > datetime.now(UTC):
                value.retry_at = state["blocked_until"]
                value.error_code = "github_rate_limit"
        return value

    def overview(self, url):
        payload = self.store.payload(url)
        if payload is None:
            raise AuthFailure("repository_metadata_pending", 409)
        return RepositoryOverview.model_validate(payload["overview"])

    def request(self, project):
        if project.archived:
            raise AuthFailure("project_archived", 409)
        if self.gate:
            try:
                self.gate.validate(self.gate.state())
            except ValueError as error:
                raise AuthFailure(
                    str(error),
                    429 if str(error) == "github_rate_limit" else 503,
                    getattr(error, "retry_after", None),
                ) from None
        return self.store.enqueue(project.repository_url)

    def verify(self, url):
        status = self.store.status(url)
        if status.cache_status == "fresh":
            return status.repository
        job, _ = self.store.enqueue(url)
        self.process_once(str(job["id"]))
        status = self.store.status(url)
        if status.error_code:
            raise ValueError(status.error_code)
        if status.cache_status != "fresh":
            raise ValueError("repository_metadata_pending")
        return status.repository

    def schedule(self):
        if not self.automatic:
            return
        if self.gate:
            self.gate.validate(self.gate.state(), automatic=True)
        for url in self.store.due():
            self.store.enqueue(url, automatic=True)

    def process_once(self, identity=None):
        job = self.store.claim(identity)
        if job is None:
            return False
        try:
            if job["automatic"] and not self.automatic:
                raise ValueError("repository_sync_disabled")
            if self.gate:
                self.gate.validate(self.gate.state(), automatic=job["automatic"])
            previous = self.store.payload(job["repository_url"])
            with self.source_factory(job["repository_url"]) as source:
                source.automatic = job["automatic"]
                source.metadata_heartbeat = lambda: self.store.heartbeat(job)
                payload = source.metadata(previous)
            self.store.finish(job, payload)
            logging.getLogger(__name__).info("GitHub metadata check completed")
        except Exception as error:
            if isinstance(error, AuthFailure) and error.code == "repository_metadata_lease_lost":
                return True
            code = public_repository_error(error, "repository_metadata_failed")
            delay = getattr(error, "retry_after", None)
            self.store.finish(
                job,
                error=code,
                retry_at=(datetime.now(UTC) + timedelta(seconds=delay) if delay else None),
            )
            logging.getLogger(__name__).warning("GitHub metadata check failed: code=%s", code)
        return True
