"""Bound PostgreSQL personal-project persistence, including atomic activity writes."""

import hashlib
from contextlib import contextmanager
from uuid import uuid4

from sqlalchemy import text

from smartregression.adapters.storage.connection import database_transaction
from smartregression.application.auth import AuthFailure
from smartregression.contracts.projects import Activity, Project

# Only application-owned state ties a project permanently to repository provenance.
_REPOSITORY_STATE = (
    "web_runs",
    "web_explorer_snapshots",
    "web_notes",
    "web_view_states",
    "web_scenarios",
    "web_assistant_threads",
    "web_repo_watches",
    "web_repository_jobs",
    "web_repository_files",
    "web_architectures",
    "web_architecture_jobs",
    "web_architecture_sources",
    "web_architecture_documents",
)
_REPOSITORY_LOCKED = " OR ".join(
    f"EXISTS(SELECT 1 FROM smartregression.{table} s "
    "WHERE s.owner_id=p.owner_id AND s.project_id=p.id)"
    for table in _REPOSITORY_STATE
)


class PostgresProjectStore:
    def __init__(self, engine):
        self.engine = engine

    @contextmanager
    def transaction(self):
        with database_transaction(self.engine) as connection:
            yield BoundProjectStore(connection)


class BoundProjectStore:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, statement, **parameters):
        return self.connection.execute(text(statement), parameters)

    def lock_owner(self, owner):
        row = self.execute(
            "SELECT verified,enabled FROM smartregression.web_users WHERE id=:owner FOR UPDATE",
            owner=owner,
        ).first()
        if row is None or not row.enabled:
            raise AuthFailure("invalid_session", 401)
        if not row.verified:
            raise AuthFailure("email_verification_required", 403)

    def active_count(self, owner):
        return self.execute(
            "SELECT count(*) FROM smartregression.web_projects "
            "WHERE owner_id=:owner AND NOT archived AND NOT deleted AND NOT purged",
            owner=owner,
        ).scalar_one()

    @staticmethod
    def project(row):
        if row is None:
            raise AuthFailure("project_not_found", 404)
        return Project.model_validate(
            {k: v for k, v in row.items() if k not in {"owner_id", "purged"}}
        )

    def get(self, owner, project, *, lock=False, include_deleted=False):
        row = (
            self.execute(
                "SELECT p.*,(" + _REPOSITORY_LOCKED + ") AS repository_locked,"
                "'owner' AS access_role, u.display_name AS owner_display_name "
                "FROM smartregression.web_projects p "
                "JOIN smartregression.web_users u ON u.id=p.owner_id "
                "WHERE p.owner_id=:owner AND p.id=:id AND NOT p.purged"
                + ("" if include_deleted else " AND NOT p.deleted")
                + (" FOR UPDATE OF p" if lock else ""),
                owner=owner,
                id=project,
            )
            .mappings()
            .first()
        )
        return self.project(row)

    def get_accessible(self, actor, project):
        row = (
            self.execute(
                "SELECT p.*,(" + _REPOSITORY_LOCKED + ") AS repository_locked,"
                "CASE WHEN p.owner_id=:actor THEN 'owner' ELSE 'member' END AS access_role,"
                "u.display_name AS owner_display_name "
                "FROM smartregression.web_projects p "
                "JOIN smartregression.web_users u ON u.id=p.owner_id "
                "LEFT JOIN smartregression.web_project_members m "
                "ON m.project_id=p.id AND m.owner_id=p.owner_id "
                "AND m.user_id=:actor AND m.status='active' "
                "WHERE p.id=:id AND NOT p.deleted AND NOT p.purged "
                "AND (p.owner_id=:actor OR m.user_id IS NOT NULL)",
                actor=actor,
                id=project,
            )
            .mappings()
            .first()
        )
        return self.project(row)

    def register_repository(self, url):
        slug = url.removeprefix("https://github.com/").lower()
        repository_id = "github-" + hashlib.sha256(slug.encode()).hexdigest()
        self.execute(
            "INSERT INTO smartregression.repositories(repository_id,source_kind) "
            "VALUES(:id,'github') ON CONFLICT(repository_id) DO NOTHING",
            id=repository_id,
        )
        kind = self.execute(
            "SELECT source_kind FROM smartregression.repositories WHERE repository_id=:id",
            id=repository_id,
        ).scalar_one()
        if kind != "github":
            raise AuthFailure("repository_identity_conflict", 409)

    def create(self, owner, identity, body):
        # Project registration authorizes the GitHub identity before report publication.
        self.register_repository(body.repository_url)
        row = (
            self.execute(
                "INSERT INTO smartregression.web_projects"
                "(id,owner_id,title,description,repository_url) "
                "VALUES(:id,:owner,:title,:description,:url) RETURNING *",
                id=identity,
                owner=owner,
                title=body.title,
                description=body.description,
                url=body.repository_url,
            )
            .mappings()
            .one()
        )
        return self.project(row)

    def update(self, owner, identity, body):
        if body.repository_url is not None:
            self.register_repository(body.repository_url)
        row = (
            self.execute(
                "UPDATE smartregression.web_projects SET title=:title,description=:description,"
                "repository_url=COALESCE(:url,repository_url),"
                "version=version+1,updated_at=CURRENT_TIMESTAMP "
                "WHERE owner_id=:owner AND id=:id RETURNING *",
                owner=owner,
                id=identity,
                title=body.title,
                description=body.description,
                url=body.repository_url,
            )
            .mappings()
            .first()
        )
        self.project(row)
        return self.get(owner, identity)

    def archive(self, owner, identity, archived):
        if archived:
            self.execute(
                "UPDATE smartregression.web_architecture_jobs SET status='interrupted',"
                "phase='Dự án đã lưu trữ; dữ liệu đã đọc vẫn được giữ',"
                "lease=NULL,lease_until=NULL,updated_at=now() "
                "WHERE owner_id=:owner AND project_id=:id AND status IN ('queued','running')",
                owner=owner,
                id=identity,
            )
        row = (
            self.execute(
                "UPDATE smartregression.web_projects SET archived=:archived,version=version+1,"
                "updated_at=CURRENT_TIMESTAMP WHERE owner_id=:owner AND id=:id RETURNING *",
                owner=owner,
                id=identity,
                archived=archived,
            )
            .mappings()
            .first()
        )
        self.project(row)
        return self.get(owner, identity)

    def has_active_work(self, owner, identity):
        return self.execute(
            "SELECT EXISTS(SELECT 1 FROM smartregression.web_runs WHERE "
            "owner_id=:owner AND project_id=:id AND (status IN ('queued','running') "
            "OR ai_status='running')) OR EXISTS(SELECT 1 FROM "
            "smartregression.web_ai_requests WHERE owner_id=:owner AND project_id=:id "
            "AND status IN ('queued','running')) OR EXISTS(SELECT 1 FROM "
            "smartregression.web_repo_watches WHERE owner_id=:owner AND project_id=:id "
            "AND lease_until>now()) OR EXISTS(SELECT 1 FROM "
            "smartregression.web_repository_jobs WHERE owner_id=:owner AND project_id=:id "
            "AND status IN ('queued','reading','parsing','summarizing')) OR EXISTS(SELECT 1 "
            "FROM smartregression.web_architecture_jobs WHERE owner_id=:owner AND project_id=:id "
            "AND status IN ('queued','running'))",
            owner=owner,
            id=identity,
        ).scalar_one()

    def set_deleted(self, owner, identity, deleted):
        self.execute(
            "UPDATE smartregression.web_projects SET deleted=:deleted,version=version+1,"
            "updated_at=CURRENT_TIMESTAMP WHERE owner_id=:owner AND id=:id",
            owner=owner,
            id=identity,
            deleted=deleted,
        )
        # Recovered projects require an explicit decision to resume external polling.
        self.execute(
            "UPDATE smartregression.web_repo_watches SET automatic=FALSE,pending=FALSE,"
            "version=version+1 WHERE owner_id=:owner AND project_id=:id",
            owner=owner,
            id=identity,
        )
        # Frozen dashboards must not keep deleted project data accessible.
        self.execute(
            "DELETE FROM smartregression.web_reporting_views WHERE owner_id=:owner", owner=owner
        )
        return self.get(owner, identity, include_deleted=True)

    def purge(self, owner, identity):
        # Remove mutable collaboration, watch, assistant and reporting rows (all granted DELETE).
        # Immutable evidence and billing tables retain FK integrity while purged=TRUE hides
        # the project permanently from trash, recovery, notifications and queries.
        self.execute(
            "DELETE FROM smartregression.web_commit_notification_reads "
            "WHERE notification_id IN ("
            "SELECT id FROM smartregression.web_commit_notifications "
            "WHERE owner_id=:owner AND project_id=:id)",
            owner=owner,
            id=identity,
        )
        for table in (
            "web_commit_impact_acks",
            "web_impact_explanations",
            "web_commit_notifications",
            "web_project_invites",
            "web_project_members",
            "web_change_notifications",
            "web_repo_watches",
            "web_assistant_messages",
            "web_assistant_threads",
        ):
            self.execute(
                f"DELETE FROM smartregression.{table} WHERE owner_id=:owner AND project_id=:id",
                owner=owner,
                id=identity,
            )
        self.execute(
            "DELETE FROM smartregression.web_reporting_views WHERE owner_id=:owner", owner=owner
        )
        self.execute(
            "UPDATE smartregression.web_projects SET deleted=TRUE,purged=TRUE,"
            "version=version+1,updated_at=CURRENT_TIMESTAMP "
            "WHERE owner_id=:owner AND id=:id",
            owner=owner,
            id=identity,
        )

    def list(self, owner, search, archived, cursor, limit, deleted=False):
        params = dict(owner=owner, search=search, archived=archived, limit=limit, deleted=deleted)
        clause = ""
        if cursor:
            clause = " AND (p.created_at,p.id)<(:stamp,CAST(:cursor_id AS uuid))"
            params.update(stamp=cursor[0], cursor_id=cursor[1])
        if deleted:
            rows = self.execute(
                "SELECT p.*,(" + _REPOSITORY_LOCKED + ") AS repository_locked,"
                "'owner' AS access_role, u.display_name AS owner_display_name "
                "FROM smartregression.web_projects p "
                "JOIN smartregression.web_users u ON u.id=p.owner_id "
                "WHERE p.owner_id=:owner AND p.deleted=TRUE AND NOT p.purged "
                "AND (strpos(lower(p.title),lower(:search))>0 OR "
                "strpos(lower(p.repository_url),lower(:search))>0)"
                + clause
                + " ORDER BY p.created_at DESC,p.id DESC LIMIT :limit",
                **params,
            ).mappings()
        else:
            rows = self.execute(
                "SELECT p.*,(" + _REPOSITORY_LOCKED + ") AS repository_locked,"
                "CASE WHEN p.owner_id=:owner THEN 'owner' ELSE 'member' END AS access_role,"
                "u.display_name AS owner_display_name "
                "FROM smartregression.web_projects p "
                "JOIN smartregression.web_users u ON u.id=p.owner_id "
                "LEFT JOIN smartregression.web_project_members m "
                "ON m.project_id=p.id AND m.owner_id=p.owner_id "
                "AND m.user_id=:owner AND m.status='active' "
                "WHERE NOT p.deleted AND NOT p.purged AND p.archived=:archived "
                "AND (p.owner_id=:owner OR m.user_id IS NOT NULL) "
                "AND (strpos(lower(p.title),lower(:search))>0 OR "
                "strpos(lower(p.repository_url),lower(:search))>0)"
                + clause
                + " ORDER BY p.created_at DESC,p.id DESC LIMIT :limit",
                **params,
            ).mappings()
        return [self.project(row) for row in rows]

    def activity(self, owner, project, action, object_id):
        self.execute(
            "INSERT INTO smartregression.web_activity(id,owner_id,project_id,action,object_id) "
            "VALUES(:id,:owner,:project,:action,:object_id)",
            id=str(uuid4()),
            owner=owner,
            project=project,
            action=action,
            object_id=object_id,
        )

    def activities(self, owner, project, cursor, limit):
        params = dict(owner=owner, project=project, limit=limit)
        clause = ""
        if cursor:
            clause = " AND (created_at,id)<(:stamp,CAST(:cursor_id AS uuid))"
            params.update(stamp=cursor[0], cursor_id=cursor[1])
        rows = self.execute(
            "SELECT id,project_id,action,object_id,created_at FROM smartregression.web_activity "
            "WHERE owner_id=:owner AND project_id=:project"
            + clause
            + " ORDER BY created_at DESC,id DESC LIMIT :limit",
            **params,
        ).mappings()
        return [Activity.model_validate(row) for row in rows]
