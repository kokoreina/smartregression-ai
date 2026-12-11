"""Bound PostgreSQL storage for project membership, invites & commit notifications."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from sqlalchemy import text

from smartregression.adapters.storage.connection import database_transaction
from smartregression.application.auth import AuthFailure
from smartregression.core.collaboration import ProjectAccess


class PostgresCollaborationStore:
    def __init__(self, engine):
        self.engine = engine

    def resolve_access(self, actor_id: str, project_id: str) -> ProjectAccess:
        with database_transaction(self.engine) as conn:
            row = (
                conn.execute(
                    text(
                        "SELECT p.id, p.owner_id, "
                        "CASE WHEN p.owner_id = :actor THEN 'owner' ELSE 'member' END AS role "
                        "FROM smartregression.web_projects p "
                        "LEFT JOIN smartregression.web_project_members m "
                        "ON m.project_id = p.id AND m.owner_id = p.owner_id "
                        "AND m.user_id = :actor AND m.status = 'active' "
                        "WHERE p.id = :project AND NOT p.deleted "
                        "AND (p.owner_id = :actor OR m.user_id IS NOT NULL)"
                    ),
                    {"actor": actor_id, "project": project_id},
                )
                .mappings()
                .first()
            )
            if row is None:
                raise AuthFailure("project_not_found", 404)
            return ProjectAccess(
                project_id=str(row["id"]),
                owner_id=str(row["owner_id"]),
                actor_id=actor_id,
                role="owner" if row["role"] == "owner" else "member",
            )

    def participants(self, owner_id: str, project_id: str) -> list[dict]:
        """Return owner + active members with effective GitHub attribution fields."""
        with database_transaction(self.engine) as conn:
            owner_row = (
                conn.execute(
                    text(
                        "SELECT p.created_at AS joined_at, u.id AS user_id, u.display_name, "
                        "u.email, u.github_login, u.github_user_id, u.github_avatar_url, "
                        "m.github_login_override, m.github_user_id_override, "
                        "COALESCE(m.watch_paths, '[]'::jsonb) AS watch_paths "
                        "FROM smartregression.web_projects p "
                        "JOIN smartregression.web_users u ON u.id = p.owner_id "
                        "LEFT JOIN smartregression.web_project_members m "
                        "ON m.project_id = p.id AND m.user_id = p.owner_id "
                        "WHERE p.owner_id = :owner AND p.id = :project AND NOT p.deleted"
                    ),
                    {"owner": owner_id, "project": project_id},
                )
                .mappings()
                .first()
            )
            if owner_row is None:
                raise AuthFailure("project_not_found", 404)
            member_rows = (
                conn.execute(
                    text(
                        "SELECT m.joined_at, u.id AS user_id, u.display_name, u.email, "
                        "u.github_login, u.github_user_id, u.github_avatar_url, "
                        "m.github_login_override, m.github_user_id_override, m.watch_paths "
                        "FROM smartregression.web_project_members m "
                        "JOIN smartregression.web_users u ON u.id = m.user_id "
                        "WHERE m.owner_id = :owner AND m.project_id = :project "
                        "AND m.status = 'active' AND m.user_id <> :owner "
                        "ORDER BY m.joined_at ASC, u.display_name ASC"
                    ),
                    {"owner": owner_id, "project": project_id},
                )
                .mappings()
                .all()
            )
        items = [self._participant_dict(owner_row, "owner")]
        items.extend(self._participant_dict(row, "member") for row in member_rows)
        return items

    @staticmethod
    def _participant_dict(row, role: Literal["owner", "member"]) -> dict:
        ov_login = row.get("github_login_override")
        ov_gid = row.get("github_user_id_override")
        prof_login = row.get("github_login")
        prof_gid = row.get("github_user_id")
        if ov_login or ov_gid:
            source = "owner_mapped"
            effective_login = ov_login or prof_login
            effective_gid = ov_gid or prof_gid
        elif prof_login or prof_gid:
            source = "profile_link"
            effective_login = prof_login
            effective_gid = prof_gid
        else:
            source = "unlinked"
            effective_login = None
            effective_gid = None
        return {
            "user_id": str(row["user_id"]),
            "display_name": row["display_name"],
            "email": row["email"],
            "role": role,
            "github_login": prof_login,
            "github_user_id": prof_gid,
            "github_login_override": ov_login,
            "github_user_id_override": ov_gid,
            "effective_github_login": effective_login,
            "effective_github_user_id": effective_gid,
            "github_avatar_url": row.get("github_avatar_url"),
            "github_source": source,
            "watch_paths": list(row.get("watch_paths") or []),
            "joined_at": row["joined_at"],
        }

    def create_invite(
        self,
        owner_id: str,
        project_id: str,
        *,
        invited_email: str | None,
        token_digest: str,
        expires_at: datetime,
    ) -> dict:
        invite_id = str(uuid4())
        with database_transaction(self.engine) as conn:
            proj = (
                conn.execute(
                    text(
                        "SELECT id, archived, deleted FROM smartregression.web_projects "
                        "WHERE owner_id = :owner AND id = :project FOR UPDATE"
                    ),
                    {"owner": owner_id, "project": project_id},
                )
                .mappings()
                .first()
            )
            if proj is None or proj["deleted"]:
                raise AuthFailure("project_not_found", 404)
            if proj["archived"]:
                raise AuthFailure("project_archived", 409)
            if not invited_email or not invited_email.strip():
                raise AuthFailure("invite_email_required", 422)
            normalized_email = invited_email.strip().lower()
            target_user = (
                conn.execute(
                    text(
                        "SELECT id, enabled FROM smartregression.web_users "
                        "WHERE lower(email) = :email"
                    ),
                    {"email": normalized_email},
                )
                .mappings()
                .first()
            )
            if target_user is None or not target_user["enabled"]:
                raise AuthFailure("invite_user_not_found", 404)
            target_user_id = str(target_user["id"])
            if target_user_id == owner_id:
                raise AuthFailure("already_project_owner", 409)
            already_member = conn.execute(
                text(
                    "SELECT 1 FROM smartregression.web_project_members "
                    "WHERE owner_id = :owner AND project_id = :project "
                    "AND user_id = :uid AND status = 'active'"
                ),
                {"owner": owner_id, "project": project_id, "uid": target_user_id},
            ).first()
            if already_member is not None:
                raise AuthFailure("already_project_member", 409)
            duplicate_pending = conn.execute(
                text(
                    "SELECT 1 FROM smartregression.web_project_invites "
                    "WHERE owner_id = :owner AND project_id = :project "
                    "AND lower(invited_email) = :email AND status = 'pending' "
                    "AND expires_at > CURRENT_TIMESTAMP"
                ),
                {"owner": owner_id, "project": project_id, "email": normalized_email},
            ).first()
            if duplicate_pending is not None:
                raise AuthFailure("invite_already_pending", 409)
            active_members = conn.execute(
                text(
                    "SELECT count(*) FROM smartregression.web_project_members "
                    "WHERE owner_id = :owner AND project_id = :project AND status = 'active' "
                    "AND user_id <> :owner"
                ),
                {"owner": owner_id, "project": project_id},
            ).scalar_one()
            if active_members >= 20:
                raise AuthFailure("project_member_limit", 409)
            pending_count = conn.execute(
                text(
                    "SELECT count(*) FROM smartregression.web_project_invites "
                    "WHERE owner_id = :owner AND project_id = :project "
                    "AND status = 'pending' AND expires_at > CURRENT_TIMESTAMP"
                ),
                {"owner": owner_id, "project": project_id},
            ).scalar_one()
            if pending_count >= 25:
                raise AuthFailure("project_invite_limit", 409)
            row = (
                conn.execute(
                    text(
                        "INSERT INTO smartregression.web_project_invites "
                        "(id, owner_id, project_id, invited_email, token_digest, invited_by, "
                        "status, expires_at) "
                        "VALUES (:id, :owner, :project, :email, :digest, :owner, 'pending', :exp) "
                        "RETURNING id, project_id, invited_email, status, expires_at, "
                        "created_at, accepted_at"
                    ),
                    {
                        "id": invite_id,
                        "owner": owner_id,
                        "project": project_id,
                        "email": normalized_email,
                        "digest": token_digest,
                        "exp": expires_at,
                    },
                )
                .mappings()
                .one()
            )
            conn.execute(
                text(
                    "INSERT INTO smartregression.web_activity "
                    "(id, owner_id, project_id, action, object_id) "
                    "VALUES (:aid, :owner, :project, 'member_invited', :oid)"
                ),
                {"aid": str(uuid4()), "owner": owner_id, "project": project_id, "oid": invite_id},
            )
            return dict(row)

    def list_project_invites(self, owner_id: str, project_id: str) -> list[dict]:
        with database_transaction(self.engine) as conn:
            conn.execute(
                text(
                    "UPDATE smartregression.web_project_invites SET status = 'expired' "
                    "WHERE owner_id = :owner AND project_id = :project "
                    "AND status = 'pending' AND expires_at <= CURRENT_TIMESTAMP"
                ),
                {"owner": owner_id, "project": project_id},
            )
            rows = (
                conn.execute(
                    text(
                        "SELECT id, project_id, invited_email, status, expires_at, "
                        "created_at, accepted_at "
                        "FROM smartregression.web_project_invites "
                        "WHERE owner_id = :owner AND project_id = :project "
                        "ORDER BY created_at DESC LIMIT 50"
                    ),
                    {"owner": owner_id, "project": project_id},
                )
                .mappings()
                .all()
            )
            return [dict(r) for r in rows]

    def revoke_invite(self, owner_id: str, project_id: str, invite_id: str) -> None:
        with database_transaction(self.engine) as conn:
            updated = conn.execute(
                text(
                    "UPDATE smartregression.web_project_invites SET status = 'revoked' "
                    "WHERE owner_id = :owner AND project_id = :project AND id = :id "
                    "AND status = 'pending' RETURNING id"
                ),
                {"owner": owner_id, "project": project_id, "id": invite_id},
            ).first()
            if updated is None:
                raise AuthFailure("invite_not_found", 404)

    def list_pending_invites_for_email(self, email: str) -> list[dict]:
        with database_transaction(self.engine) as conn:
            rows = (
                conn.execute(
                    text(
                        "SELECT i.id, i.project_id, p.title AS project_title, "
                        "p.repository_url, u.display_name AS owner_display_name, "
                        "i.expires_at, i.created_at "
                        "FROM smartregression.web_project_invites i "
                        "JOIN smartregression.web_projects p "
                        "ON p.owner_id = i.owner_id AND p.id = i.project_id "
                        "JOIN smartregression.web_users u ON u.id = i.owner_id "
                        "WHERE i.invited_email = :email AND i.status = 'pending' "
                        "AND i.expires_at > CURRENT_TIMESTAMP "
                        "AND NOT p.deleted AND NOT p.archived "
                        "ORDER BY i.created_at DESC LIMIT 25"
                    ),
                    {"email": email.strip().lower()},
                )
                .mappings()
                .all()
            )
            return [dict(r) for r in rows]

    def accept_invite(
        self,
        *,
        user_id: str,
        user_email: str,
        token_digest: str | None = None,
        invite_id: str | None = None,
        github_profile: tuple[str | None, int | None, str | None] | None = None,
    ) -> dict:
        with database_transaction(self.engine) as conn:
            if token_digest:
                invite = (
                    conn.execute(
                        text(
                            "SELECT * FROM smartregression.web_project_invites "
                            "WHERE token_digest = :digest FOR UPDATE"
                        ),
                        {"digest": token_digest},
                    )
                    .mappings()
                    .first()
                )
            elif invite_id:
                invite = (
                    conn.execute(
                        text(
                            "SELECT * FROM smartregression.web_project_invites "
                            "WHERE id = :id FOR UPDATE"
                        ),
                        {"id": invite_id},
                    )
                    .mappings()
                    .first()
                )
            else:
                raise AuthFailure("invalid_invite", 422)

            if invite is None or invite["status"] != "pending":
                raise AuthFailure("invite_invalid_or_expired", 404)
            now = datetime.now(UTC)
            if invite["expires_at"] <= now:
                conn.execute(
                    text(
                        "UPDATE smartregression.web_project_invites "
                        "SET status = 'expired' WHERE id = :id"
                    ),
                    {"id": invite["id"]},
                )
                raise AuthFailure("invite_invalid_or_expired", 410)
            if invite["invited_email"] and invite["invited_email"] != user_email.strip().lower():
                raise AuthFailure("invite_email_mismatch", 403)

            project = (
                conn.execute(
                    text(
                        "SELECT id, owner_id, title, archived, deleted "
                        "FROM smartregression.web_projects "
                        "WHERE owner_id = :owner AND id = :project FOR UPDATE"
                    ),
                    {"owner": invite["owner_id"], "project": invite["project_id"]},
                )
                .mappings()
                .first()
            )
            if project is None or project["deleted"]:
                raise AuthFailure("project_not_found", 404)
            if project["archived"]:
                raise AuthFailure("project_archived", 409)

            if github_profile is not None:
                g_login, g_id, g_avatar = github_profile
                conn.execute(
                    text(
                        "UPDATE smartregression.web_users "
                        "SET github_login = :login, github_user_id = :gid, "
                        "github_avatar_url = :avatar WHERE id = :uid"
                    ),
                    {"login": g_login, "gid": g_id, "avatar": g_avatar, "uid": user_id},
                )

            role: Literal["owner", "member"] = (
                "owner" if str(project["owner_id"]) == user_id else "member"
            )
            if role == "member":
                conn.execute(
                    text(
                        "INSERT INTO smartregression.web_project_members "
                        "(project_id, user_id, owner_id, role, status, invited_by, joined_at) "
                        "VALUES (:project, :uid, :owner, 'member', 'active', :inviter, "
                        "CURRENT_TIMESTAMP) "
                        "ON CONFLICT (project_id, user_id) DO UPDATE "
                        "SET status = 'active', revoked_at = NULL, joined_at = CURRENT_TIMESTAMP"
                    ),
                    {
                        "project": invite["project_id"],
                        "uid": user_id,
                        "owner": invite["owner_id"],
                        "inviter": invite["invited_by"],
                    },
                )
            conn.execute(
                text(
                    "UPDATE smartregression.web_project_invites "
                    "SET status = 'accepted', accepted_by = :uid, accepted_at = CURRENT_TIMESTAMP "
                    "WHERE id = :id"
                ),
                {"uid": user_id, "id": invite["id"]},
            )
            conn.execute(
                text(
                    "INSERT INTO smartregression.web_activity "
                    "(id, owner_id, project_id, action, object_id) "
                    "VALUES (:aid, :owner, :project, 'member_joined', :oid)"
                ),
                {
                    "aid": str(uuid4()),
                    "owner": invite["owner_id"],
                    "project": invite["project_id"],
                    "oid": user_id,
                },
            )
            effective_login = conn.execute(
                text("SELECT github_login FROM smartregression.web_users WHERE id = :uid"),
                {"uid": user_id},
            ).scalar()
            return {
                "project_id": project["id"],
                "project_title": project["title"],
                "role": role,
                "github_login": effective_login,
            }

    def update_member_github(
        self,
        owner_id: str,
        project_id: str,
        member_id: str,
        github_login: str | None,
        github_user_id: int | None,
    ) -> None:
        with database_transaction(self.engine) as conn:
            if member_id == owner_id:
                conn.execute(
                    text(
                        "INSERT INTO smartregression.web_project_members "
                        "(project_id, user_id, owner_id, role, status, github_login_override, "
                        "github_user_id_override, invited_by) "
                        "VALUES (:project, :uid, :owner, 'owner', 'active', :login, :gid, :owner) "
                        "ON CONFLICT (project_id, user_id) DO UPDATE "
                        "SET github_login_override = :login, github_user_id_override = :gid"
                    ),
                    {
                        "project": project_id,
                        "uid": member_id,
                        "owner": owner_id,
                        "login": github_login,
                        "gid": github_user_id,
                    },
                )
                return
            row = conn.execute(
                text(
                    "UPDATE smartregression.web_project_members "
                    "SET github_login_override = :login, github_user_id_override = :gid "
                    "WHERE owner_id = :owner AND project_id = :project "
                    "AND user_id = :uid AND status = 'active' RETURNING user_id"
                ),
                {
                    "owner": owner_id,
                    "project": project_id,
                    "uid": member_id,
                    "login": github_login,
                    "gid": github_user_id,
                },
            ).first()
            if row is None:
                raise AuthFailure("member_not_found", 404)

    def revoke_member(self, owner_id: str, project_id: str, member_id: str) -> None:
        if member_id == owner_id:
            raise AuthFailure("cannot_remove_owner", 409)
        with database_transaction(self.engine) as conn:
            row = conn.execute(
                text(
                    "UPDATE smartregression.web_project_members "
                    "SET status = 'revoked', revoked_at = CURRENT_TIMESTAMP "
                    "WHERE owner_id = :owner AND project_id = :project "
                    "AND user_id = :uid AND status = 'active' RETURNING user_id"
                ),
                {"owner": owner_id, "project": project_id, "uid": member_id},
            ).first()
            if row is None:
                raise AuthFailure("member_not_found", 404)
            conn.execute(
                text(
                    "INSERT INTO smartregression.web_activity "
                    "(id, owner_id, project_id, action, object_id) "
                    "VALUES (:aid, :owner, :project, 'member_removed', :oid)"
                ),
                {"aid": str(uuid4()), "owner": owner_id, "project": project_id, "oid": member_id},
            )

    def update_watch_paths(
        self, owner_id: str, project_id: str, actor_id: str, role: str, paths: list[str]
    ) -> list[str]:
        encoded = json.dumps(paths, ensure_ascii=False)
        with database_transaction(self.engine) as conn:
            if actor_id == owner_id:
                conn.execute(
                    text(
                        "INSERT INTO smartregression.web_project_members "
                        "(project_id, user_id, owner_id, role, status, watch_paths, invited_by) "
                        "VALUES (:project, :uid, :owner, 'owner', 'active', "
                        "CAST(:paths AS jsonb), :owner) "
                        "ON CONFLICT (project_id, user_id) DO UPDATE "
                        "SET watch_paths = CAST(:paths AS jsonb)"
                    ),
                    {
                        "project": project_id,
                        "uid": actor_id,
                        "owner": owner_id,
                        "paths": encoded,
                    },
                )
            else:
                row = conn.execute(
                    text(
                        "UPDATE smartregression.web_project_members "
                        "SET watch_paths = CAST(:paths AS jsonb) "
                        "WHERE owner_id = :owner AND project_id = :project "
                        "AND user_id = :uid AND status = 'active' RETURNING user_id"
                    ),
                    {
                        "owner": owner_id,
                        "project": project_id,
                        "uid": actor_id,
                        "paths": encoded,
                    },
                ).first()
                if row is None:
                    raise AuthFailure("project_not_found", 404)
        return paths

    def active_projects_for_repository(self, repository_url: str) -> list[tuple[str, str]]:
        with database_transaction(self.engine) as conn:
            rows = conn.execute(
                text(
                    "SELECT p.owner_id, p.id FROM smartregression.web_projects p "
                    "JOIN smartregression.web_users u ON u.id = p.owner_id "
                    "WHERE lower(p.repository_url) = :url "
                    "AND NOT p.archived AND NOT p.deleted AND u.enabled AND u.verified"
                ),
                {"url": repository_url.lower()},
            ).all()
            return [(str(r.owner_id), str(r.id)) for r in rows]

    def save_commit_notification(
        self,
        *,
        owner_id: str,
        project_id: str,
        branch: str,
        base_commit: str | None,
        target_commit: str,
        commits: list[dict],
        summary: dict,
        summary_digest: str,
    ) -> str | None:
        nid = str(uuid4())
        with database_transaction(self.engine) as conn:
            row = conn.execute(
                text(
                    "INSERT INTO smartregression.web_commit_notifications "
                    "(id, owner_id, project_id, branch, base_commit, target_commit, "
                    "commit_count, commits, summary, summary_digest) "
                    "VALUES (:id, :owner, :project, :branch, :base, :target, :count, "
                    "CAST(:commits AS jsonb), CAST(:summary AS jsonb), :digest) "
                    "ON CONFLICT (owner_id, project_id, target_commit) DO NOTHING "
                    "RETURNING id"
                ),
                {
                    "id": nid,
                    "owner": owner_id,
                    "project": project_id,
                    "branch": branch[:200],
                    "base": base_commit,
                    "target": target_commit,
                    "count": max(1, min(len(commits), 50)),
                    "commits": json.dumps(commits[:20], ensure_ascii=False),
                    "summary": json.dumps(summary, ensure_ascii=False),
                    "digest": summary_digest,
                },
            ).first()
            return str(row.id) if row else None

    def get_commit_notification(self, owner_id: str, project_id: str, notification_id: str) -> dict:
        with database_transaction(self.engine) as conn:
            row = (
                conn.execute(
                    text(
                        "SELECT n.*, p.title AS project_title, p.repository_url "
                        "FROM smartregression.web_commit_notifications n "
                        "JOIN smartregression.web_projects p "
                        "ON p.owner_id = n.owner_id AND p.id = n.project_id "
                        "WHERE n.owner_id = :owner AND n.project_id = :project AND n.id = :nid "
                        "AND NOT p.deleted"
                    ),
                    {"owner": owner_id, "project": project_id, "nid": notification_id},
                )
                .mappings()
                .first()
            )
            if row is None:
                raise AuthFailure("notification_not_found", 404)
            return dict(row)

    def save_ai_summary(
        self, owner_id: str, project_id: str, notification_id: str, ai_summary: dict
    ) -> dict:
        with database_transaction(self.engine) as conn:
            row = (
                conn.execute(
                    text(
                        "UPDATE smartregression.web_commit_notifications "
                        "SET ai_summary = CAST(:ai AS jsonb) "
                        "WHERE owner_id = :owner AND project_id = :project AND id = :nid "
                        "RETURNING *"
                    ),
                    {
                        "ai": json.dumps(ai_summary, ensure_ascii=False),
                        "owner": owner_id,
                        "project": project_id,
                        "nid": notification_id,
                    },
                )
                .mappings()
                .first()
            )
            if row is None:
                raise AuthFailure("notification_not_found", 404)
            return dict(row)

    def list_notifications_for_user(
        self,
        actor_id: str,
        *,
        project_id: str | None = None,
        unread_only: bool = False,
        cursor: tuple | None = None,
        limit: int = 20,
    ) -> list[dict]:
        clauses = [
            "NOT p.deleted",
            "(p.owner_id = :actor OR m.user_id IS NOT NULL)",
        ]
        params: dict = {"actor": actor_id, "limit": limit}
        if project_id:
            clauses.append("n.project_id = :project")
            params["project"] = project_id
        if unread_only:
            clauses.append("r.read_at IS NULL")
        if cursor:
            clauses.append("(n.created_at, n.id) < (:cursor_at, :cursor_id)")
            params["cursor_at"], params["cursor_id"] = cursor
        where = " AND ".join(clauses)
        with database_transaction(self.engine) as conn:
            rows = (
                conn.execute(
                    text(
                        "SELECT n.*, p.title AS project_title, p.repository_url, "
                        "CASE WHEN p.owner_id = :actor THEN 'owner' ELSE 'member' END "
                        "AS your_role, "
                        "r.read_at, COALESCE(m.watch_paths, '[]'::jsonb) AS my_watch_paths "
                        "FROM smartregression.web_commit_notifications n "
                        "JOIN smartregression.web_projects p "
                        "ON p.owner_id = n.owner_id AND p.id = n.project_id "
                        "LEFT JOIN smartregression.web_project_members m "
                        "ON m.project_id = p.id AND m.owner_id = p.owner_id "
                        "AND m.user_id = :actor AND m.status = 'active' "
                        "LEFT JOIN smartregression.web_commit_notification_reads r "
                        "ON r.notification_id = n.id AND r.user_id = :actor "
                        f"WHERE {where} "
                        "ORDER BY n.created_at DESC, n.id DESC LIMIT :limit"
                    ),
                    params,
                )
                .mappings()
                .all()
            )
            return [dict(r) for r in rows]

    def unread_counts(self, actor_id: str, email: str) -> tuple[int, int]:
        with database_transaction(self.engine) as conn:
            unread = conn.execute(
                text(
                    "SELECT count(*) "
                    "FROM smartregression.web_commit_notifications n "
                    "JOIN smartregression.web_projects p "
                    "ON p.owner_id = n.owner_id AND p.id = n.project_id "
                    "LEFT JOIN smartregression.web_project_members m "
                    "ON m.project_id = p.id AND m.owner_id = p.owner_id "
                    "AND m.user_id = :actor AND m.status = 'active' "
                    "LEFT JOIN smartregression.web_commit_notification_reads r "
                    "ON r.notification_id = n.id AND r.user_id = :actor "
                    "WHERE NOT p.deleted AND (p.owner_id = :actor OR m.user_id IS NOT NULL) "
                    "AND r.read_at IS NULL"
                ),
                {"actor": actor_id},
            ).scalar_one()
            invites = conn.execute(
                text(
                    "SELECT count(*) FROM smartregression.web_project_invites i "
                    "JOIN smartregression.web_projects p "
                    "ON p.owner_id = i.owner_id AND p.id = i.project_id "
                    "WHERE i.invited_email = :email AND i.status = 'pending' "
                    "AND i.expires_at > CURRENT_TIMESTAMP "
                    "AND NOT p.deleted AND NOT p.archived"
                ),
                {"email": email.strip().lower()},
            ).scalar_one()
            return int(unread), int(invites)

    def mark_read(self, actor_id: str, notification_id: str) -> None:
        with database_transaction(self.engine) as conn:
            allowed = conn.execute(
                text(
                    "SELECT n.id FROM smartregression.web_commit_notifications n "
                    "JOIN smartregression.web_projects p "
                    "ON p.owner_id = n.owner_id AND p.id = n.project_id "
                    "LEFT JOIN smartregression.web_project_members m "
                    "ON m.project_id = p.id AND m.owner_id = p.owner_id "
                    "AND m.user_id = :actor AND m.status = 'active' "
                    "WHERE n.id = :nid AND NOT p.deleted "
                    "AND (p.owner_id = :actor OR m.user_id IS NOT NULL)"
                ),
                {"actor": actor_id, "nid": notification_id},
            ).first()
            if allowed is None:
                raise AuthFailure("notification_not_found", 404)
            conn.execute(
                text(
                    "INSERT INTO smartregression.web_commit_notification_reads "
                    "(notification_id, user_id) VALUES (:nid, :actor) "
                    "ON CONFLICT (notification_id, user_id) DO NOTHING"
                ),
                {"nid": notification_id, "actor": actor_id},
            )

    def mark_all_read(self, actor_id: str, project_id: str | None = None) -> None:
        clauses = [
            "NOT p.deleted",
            "(p.owner_id = :actor OR m.user_id IS NOT NULL)",
            "r.read_at IS NULL",
        ]
        params: dict = {"actor": actor_id}
        if project_id:
            clauses.append("n.project_id = :project")
            params["project"] = project_id
        where = " AND ".join(clauses)
        with database_transaction(self.engine) as conn:
            conn.execute(
                text(
                    "INSERT INTO smartregression.web_commit_notification_reads "
                    "(notification_id, user_id) "
                    "SELECT n.id, :actor "
                    "FROM smartregression.web_commit_notifications n "
                    "JOIN smartregression.web_projects p "
                    "ON p.owner_id = n.owner_id AND p.id = n.project_id "
                    "LEFT JOIN smartregression.web_project_members m "
                    "ON m.project_id = p.id AND m.owner_id = p.owner_id "
                    "AND m.user_id = :actor AND m.status = 'active' "
                    "LEFT JOIN smartregression.web_commit_notification_reads r "
                    "ON r.notification_id = n.id AND r.user_id = :actor "
                    f"WHERE {where} "
                    "ON CONFLICT (notification_id, user_id) DO NOTHING"
                ),
                params,
            )

    def upsert_impact_ack(
        self,
        owner_id: str,
        project_id: str,
        target_commit: str,
        user_id: str,
        status: str,
        note: str,
        matched_watch_paths: list[str],
    ) -> dict:
        with database_transaction(self.engine) as conn:
            row = (
                conn.execute(
                    text(
                        "INSERT INTO smartregression.web_commit_impact_acks "
                        "(owner_id, project_id, target_commit, user_id, status, note, "
                        "matched_watch_paths) "
                        "VALUES (:owner, :project, :commit, :user, :status, :note, "
                        "CAST(:paths AS jsonb)) "
                        "ON CONFLICT (owner_id, project_id, target_commit, user_id) "
                        "DO UPDATE SET status = EXCLUDED.status, note = EXCLUDED.note, "
                        "matched_watch_paths = EXCLUDED.matched_watch_paths, "
                        "updated_at = CURRENT_TIMESTAMP "
                        "RETURNING owner_id, project_id, target_commit, user_id, status, "
                        "note, matched_watch_paths, updated_at"
                    ),
                    {
                        "owner": owner_id,
                        "project": project_id,
                        "commit": target_commit,
                        "user": user_id,
                        "status": status,
                        "note": note,
                        "paths": json.dumps(matched_watch_paths[:20], ensure_ascii=False),
                    },
                )
                .mappings()
                .one()
            )
            # Mark any matching commit notification as read for this user too
            conn.execute(
                text(
                    "INSERT INTO smartregression.web_commit_notification_reads "
                    "(notification_id, user_id) "
                    "SELECT id, :user FROM smartregression.web_commit_notifications "
                    "WHERE owner_id = :owner AND project_id = :project "
                    "AND target_commit = :commit "
                    "ON CONFLICT (notification_id, user_id) DO NOTHING"
                ),
                {
                    "owner": owner_id,
                    "project": project_id,
                    "commit": target_commit,
                    "user": user_id,
                },
            )
            return dict(row)

    def list_impact_acks_for_commits(
        self, owner_id: str, project_id: str, commits: list[str]
    ) -> dict[str, dict[str, dict]]:
        unique = list(dict.fromkeys(c for c in commits if c))
        if not unique:
            return {}
        with database_transaction(self.engine) as conn:
            rows = (
                conn.execute(
                    text(
                        "SELECT a.target_commit, a.user_id, a.status, a.note, "
                        "a.matched_watch_paths, a.updated_at, u.display_name, u.github_login "
                        "FROM smartregression.web_commit_impact_acks a "
                        "JOIN smartregression.web_users u ON u.id = a.user_id "
                        "WHERE a.owner_id = :owner AND a.project_id = :project "
                        "AND a.target_commit = ANY(CAST(:commits AS text[]))"
                    ),
                    {"owner": owner_id, "project": project_id, "commits": unique},
                )
                .mappings()
                .all()
            )
        grouped: dict[str, dict[str, dict]] = {}
        for r in rows:
            commit_map = grouped.setdefault(str(r["target_commit"]), {})
            commit_map[str(r["user_id"])] = {
                "user_id": str(r["user_id"]),
                "display_name": r["display_name"],
                "github_login": r["github_login"],
                "status": r["status"],
                "note": r["note"],
                "matched_watch_paths": list(r.get("matched_watch_paths") or []),
                "updated_at": r["updated_at"],
            }
        return grouped

    def get_notification_by_commit(
        self, owner_id: str, project_id: str, target_commit: str
    ) -> dict | None:
        with database_transaction(self.engine) as conn:
            row = (
                conn.execute(
                    text(
                        "SELECT * FROM smartregression.web_commit_notifications "
                        "WHERE owner_id = :owner AND project_id = :project "
                        "AND target_commit = :commit LIMIT 1"
                    ),
                    {"owner": owner_id, "project": project_id, "commit": target_commit},
                )
                .mappings()
                .first()
            )
            return dict(row) if row else None
