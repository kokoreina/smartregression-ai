"""Owner-scoped project use cases; persistence and remote verification are ports."""

import base64
import json
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime
from typing import Protocol
from uuid import UUID, uuid4

from smartregression.application.auth import AuthFailure
from smartregression.application.repository_errors import public_repository_error
from smartregression.contracts.projects import (
    Activity,
    ActivityPage,
    Project,
    ProjectCreate,
    ProjectPage,
    ProjectUpdate,
)


class ProjectTransaction(Protocol):
    def lock_owner(self, owner: str) -> None: ...
    def active_count(self, owner: str) -> int: ...
    def get(
        self, owner: str, project: str, *, lock: bool = False, include_deleted: bool = False
    ) -> Project: ...
    def create(self, owner: str, identity: str, body: ProjectCreate) -> Project: ...
    def update(self, owner: str, identity: str, body: ProjectUpdate) -> Project: ...
    def archive(self, owner: str, identity: str, archived: bool) -> Project: ...
    def set_deleted(self, owner: str, identity: str, deleted: bool) -> Project: ...
    def has_active_work(self, owner: str, identity: str) -> bool: ...
    def list(
        self,
        owner: str,
        search: str,
        archived: bool,
        cursor: tuple | None,
        limit: int,
        deleted: bool = False,
    ) -> list[Project]: ...
    def activity(self, owner: str, project: str, action: str, object_id: str) -> None: ...
    def activities(
        self, owner: str, project: str, cursor: tuple | None, limit: int
    ) -> list[Activity]: ...


class ProjectStore(Protocol):
    def transaction(self) -> AbstractContextManager[ProjectTransaction]: ...


def decode_cursor(value: str | None) -> tuple | None:
    if value is None:
        return None
    try:
        if len(value) > 256:
            raise ValueError()
        stamp, identity = json.loads(base64.urlsafe_b64decode(value.encode()))
        parsed = datetime.fromisoformat(stamp)
        if parsed.tzinfo is None:
            raise ValueError()
        return parsed, str(UUID(identity))
    except ValueError, TypeError, UnicodeError:
        raise AuthFailure("invalid_cursor", 422) from None


def page_cursor(items: list, limit: int) -> str | None:
    if len(items) <= limit:
        return None
    last = items[limit - 1]
    return base64.urlsafe_b64encode(
        json.dumps([last.created_at.isoformat(), str(last.id)]).encode()
    ).decode()


MAX_ACTIVE_PROJECTS = 20


class ProjectService:
    def __init__(
        self,
        store: ProjectStore,
        inspect: Callable[[str], object],
        tree: Callable | None = None,
        repository_sync=None,
    ):
        self.store, self.inspect = store, inspect
        self.tree_reader = tree
        self.repository_sync = repository_sync

    def repository(self, owner: str, identity: str):
        project = self.get(owner, identity)
        if self.repository_sync:
            return self.repository_sync.overview(project.repository_url)
        try:
            return self.inspect(project.repository_url)
        except (ValueError, KeyError, TypeError) as error:
            raise AuthFailure(
                public_repository_error(error, "repository_lookup_failed"), 422
            ) from None

    def tree(self, owner: str, identity: str, commit: str):
        from smartregression.contracts.repository import RepositoryTreeRequest

        project = self.get(owner, identity)
        if self.tree_reader is None:
            raise AuthFailure("repository_unavailable", 503)
        try:
            return self.tree_reader(
                RepositoryTreeRequest(repository_url=project.repository_url, commit=commit)
            )
        except (ValueError, KeyError, TypeError) as error:
            raise AuthFailure(
                public_repository_error(error, "repository_tree_failed"), 422
            ) from None

    def _require_microservice_repository(self, repository_url: str, overview) -> None:
        from smartregression.contracts.repository import RepositoryTreeRequest
        from smartregression.core.microservice_gate import is_microservice_repository

        if self.tree_reader is None:
            return
        commits = getattr(overview, "commits", None) or []
        if not commits:
            return
        commit_sha = getattr(commits[0], "sha", None)
        if not commit_sha:
            return
        try:
            tree = self.tree_reader(
                RepositoryTreeRequest(repository_url=repository_url, commit=commit_sha)
            )
        except (ValueError, KeyError, TypeError) as error:
            raise AuthFailure(
                public_repository_error(error, "repository_tree_failed"), 422
            ) from None
        entries = getattr(tree, "entries", None) or []
        paths = [getattr(entry, "path", "") for entry in entries]
        if not is_microservice_repository(paths):
            raise AuthFailure("microservice_architecture_required", 422)

    def create(self, owner: str, body: ProjectCreate) -> Project:
        try:
            overview = self.inspect(body.repository_url)
        except (ValueError, KeyError, TypeError) as error:
            raise AuthFailure(
                public_repository_error(error, "repository_lookup_failed"), 422
            ) from None
        self._require_microservice_repository(body.repository_url, overview)
        with self.store.transaction() as tx:
            tx.lock_owner(owner)
            if tx.active_count(owner) >= MAX_ACTIVE_PROJECTS:
                raise AuthFailure("active_project_limit", 409)
            result = tx.create(owner, str(uuid4()), body)
            tx.activity(owner, str(result.id), "project_created", str(result.id))
            return result

    def list(
        self,
        owner: str,
        search: str = "",
        archived: bool = False,
        cursor: str | None = None,
        limit: int = 25,
        deleted: bool = False,
    ) -> ProjectPage:
        with self.store.transaction() as tx:
            items = tx.list(owner, search, archived, decode_cursor(cursor), limit + 1, deleted)
        return ProjectPage(items=items[:limit], next_cursor=page_cursor(items, limit))

    def get(self, owner: str, identity: str) -> Project:
        with self.store.transaction() as tx:
            return tx.get(owner, identity)

    def get_accessible(self, actor: str, identity: str) -> Project:
        with self.store.transaction() as tx:
            getter = getattr(tx, "get_accessible", None)
            if getter is not None:
                return getter(actor, identity)
            return tx.get(actor, identity)

    def update(self, owner: str, identity: str, body: ProjectUpdate) -> Project:
        # Authenticate/authorize before remote I/O; never hold a DB lock while querying GitHub.
        if body.repository_url is not None:
            current = self.get(owner, identity)
            if current.repository_url.lower() != body.repository_url.lower():
                if current.repository_locked:
                    raise AuthFailure("repository_locked", 409)
                try:
                    overview = self.inspect(body.repository_url)
                except (ValueError, KeyError, TypeError) as error:
                    raise AuthFailure(
                        public_repository_error(error, "repository_lookup_failed"), 422
                    ) from None
                self._require_microservice_repository(body.repository_url, overview)
        with self.store.transaction() as tx:
            tx.lock_owner(owner)
            current = tx.get(owner, identity, lock=True)
            if current.version != body.version:
                raise AuthFailure("version_conflict", 409)
            if body.repository_url is not None:
                if current.repository_url.lower() == body.repository_url.lower():
                    body = body.model_copy(update={"repository_url": current.repository_url})
                elif current.repository_locked:
                    raise AuthFailure("repository_locked", 409)
            result = tx.update(owner, identity, body)
            tx.activity(owner, identity, "project_updated", identity)
            return result

    def delete(self, owner: str, identity: str, version: int) -> None:
        """Move to trash, retaining immutable evidence and accounting records."""
        with self.store.transaction() as tx:
            tx.lock_owner(owner)
            current = tx.get(owner, identity, lock=True)
            if current.version != version:
                raise AuthFailure("version_conflict", 409)
            if tx.has_active_work(owner, identity):
                raise AuthFailure("project_busy", 409)
            tx.set_deleted(owner, identity, True)
            tx.activity(owner, identity, "project_deleted", identity)

    def purge(self, owner: str, identity: str, version: int) -> None:
        """Permanently remove a trashed project while preserving immutable audit/billing rows."""
        with self.store.transaction() as tx:
            tx.lock_owner(owner)
            current = tx.get(owner, identity, lock=True, include_deleted=True)
            if current.version != version:
                raise AuthFailure("version_conflict", 409)
            if not current.deleted:
                raise AuthFailure("project_not_deleted", 409)
            if tx.has_active_work(owner, identity):
                raise AuthFailure("project_busy", 409)
            tx.purge(owner, identity)
            tx.activity(owner, identity, "project_purged", identity)

    def recover(self, owner: str, identity: str, version: int) -> Project:
        with self.store.transaction() as tx:
            tx.lock_owner(owner)
            current = tx.get(owner, identity, lock=True, include_deleted=True)
            if current.version != version:
                raise AuthFailure("version_conflict", 409)
            if not current.deleted:
                raise AuthFailure("project_not_deleted", 409)
            if not current.archived and tx.active_count(owner) >= MAX_ACTIVE_PROJECTS:
                raise AuthFailure("active_project_limit", 409)
            result = tx.set_deleted(owner, identity, False)
            tx.activity(owner, identity, "project_recovered", identity)
            return result

    def archive(self, owner: str, identity: str, version: int, archived: bool) -> Project:
        with self.store.transaction() as tx:
            tx.lock_owner(owner)
            current = tx.get(owner, identity, lock=True)
            if current.version != version:
                raise AuthFailure("version_conflict", 409)
            if current.archived == archived:
                return current
            if not archived and tx.active_count(owner) >= MAX_ACTIVE_PROJECTS:
                raise AuthFailure("active_project_limit", 409)
            result = tx.archive(owner, identity, archived)
            tx.activity(
                owner, identity, "project_archived" if archived else "project_restored", identity
            )
            return result

    def activity(
        self,
        owner: str,
        identity: str,
        cursor: str | None = None,
        limit: int = 25,
    ) -> ActivityPage:
        with self.store.transaction() as tx:
            tx.get(owner, identity)
            items = tx.activities(owner, identity, decode_cursor(cursor), limit + 1)
        return ActivityPage(items=items[:limit], next_cursor=page_cursor(items, limit))
