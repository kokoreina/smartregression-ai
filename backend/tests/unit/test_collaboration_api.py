"""API and service boundary tests for project collaboration, RBAC, notifications & AI digests."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from smartregression.api.main import create_app
from smartregression.api.project_dependencies import product_csrf, verified_owner
from smartregression.application.auth import AuthFailure, AuthService, User
from smartregression.application.collaboration import CollaborationService
from smartregression.auth_config import AuthSettings
from smartregression.contracts.repository import RepositoryCommit, RepositoryOverview
from smartregression.core.collaboration import ProjectAccess


class FakeCollaborationStore:
    def __init__(self, owner: User, member: User, outsider: User, project_id: str):
        self.users = {owner.id: owner, member.id: member, outsider.id: outsider}
        self.owner_id = owner.id
        self.project_id = project_id
        self.project_title = "SmartRegression"
        self.repository_url = "https://github.com/kokoreina/smartregression-ai"
        self.members: dict[str, dict] = {}
        self.owner_watch_paths: list[str] = []
        self.invites: dict[str, dict] = {}
        self.notifications: dict[str, dict] = {}
        self.reads: dict[tuple[str, str], datetime] = {}

    def _u(self, uid: str) -> User:
        return self.users[uid]

    def resolve_access(self, actor_id: str, project_id: str) -> ProjectAccess:
        if project_id != self.project_id:
            raise AuthFailure("project_not_found", 404)
        if actor_id == self.owner_id:
            return ProjectAccess(project_id, self.owner_id, actor_id, "owner")
        m = self.members.get(actor_id)
        if m and m["status"] == "active":
            return ProjectAccess(project_id, self.owner_id, actor_id, "member")
        raise AuthFailure("project_not_found", 404)

    @staticmethod
    def _participant(user: User, role: str, m: dict | None, watch_paths: list[str]) -> dict:
        ov_login = m["github_login_override"] if m else None
        ov_gid = m["github_user_id_override"] if m else None
        if ov_login or ov_gid:
            src = "owner_mapped"
            eff_login = ov_login or user.github_login
            eff_gid = ov_gid or user.github_user_id
        elif user.github_login or user.github_user_id:
            src = "profile_link"
            eff_login = user.github_login
            eff_gid = user.github_user_id
        else:
            src = "unlinked"
            eff_login = None
            eff_gid = None
        return {
            "user_id": user.id,
            "display_name": user.display_name,
            "email": user.email,
            "role": role,
            "github_login": user.github_login,
            "github_user_id": user.github_user_id,
            "github_login_override": ov_login,
            "github_user_id_override": ov_gid,
            "effective_github_login": eff_login,
            "effective_github_user_id": eff_gid,
            "github_avatar_url": user.github_avatar_url,
            "github_source": src,
            "watch_paths": list(watch_paths),
            "joined_at": m["joined_at"] if m else datetime.now(UTC),
        }

    def participants(self, owner_id: str, project_id: str) -> list[dict]:
        owner = self._u(owner_id)
        out = [self._participant(owner, "owner", None, self.owner_watch_paths)]
        for m in self.members.values():
            if m["status"] != "active":
                continue
            out.append(self._participant(self._u(m["user_id"]), "member", m, m["watch_paths"]))
        return out

    def create_invite(self, owner_id, project_id, *, invited_email, token_digest, expires_at):
        if not invited_email or not invited_email.strip():
            raise AuthFailure("invite_email_required", 422)
        normalized = invited_email.strip().lower()
        target = next(
            (u for u in self.users.values() if u.email.lower() == normalized and u.enabled),
            None,
        )
        if target is None:
            raise AuthFailure("invite_user_not_found", 404)
        if target.id == owner_id:
            raise AuthFailure("already_project_owner", 409)
        existing_member = self.members.get(target.id)
        if existing_member and existing_member["status"] == "active":
            raise AuthFailure("already_project_member", 409)
        if any(
            r["owner_id"] == owner_id
            and r["project_id"] == project_id
            and r["status"] == "pending"
            and (r["invited_email"] or "").lower() == normalized
            and r["expires_at"] > datetime.now(UTC)
            for r in self.invites.values()
        ):
            raise AuthFailure("invite_already_pending", 409)
        iid = str(uuid4())
        row = {
            "id": iid,
            "owner_id": owner_id,
            "project_id": project_id,
            "token_digest": token_digest,
            "invited_email": normalized,
            "status": "pending",
            "expires_at": expires_at,
            "created_at": datetime.now(UTC),
            "accepted_at": None,
        }
        self.invites[iid] = row
        return {k: v for k, v in row.items() if k not in {"owner_id", "token_digest"}}

    def list_project_invites(self, owner_id, project_id) -> list[dict]:
        return [
            {k: v for k, v in r.items() if k not in {"owner_id", "token_digest"}}
            for r in self.invites.values()
            if r["owner_id"] == owner_id
            and r["project_id"] == project_id
            and r["status"] == "pending"
        ]

    def revoke_invite(self, owner_id, project_id, invite_id) -> None:
        row = self.invites.get(invite_id)
        if not row or row["status"] != "pending":
            raise AuthFailure("invite_not_found", 404)
        row["status"] = "revoked"

    def list_pending_invites_for_email(self, email: str) -> list[dict]:
        owner = self._u(self.owner_id)
        return [
            {
                "id": r["id"],
                "project_id": r["project_id"],
                "project_title": self.project_title,
                "repository_url": self.repository_url,
                "owner_display_name": owner.display_name,
                "expires_at": r["expires_at"],
                "created_at": r["created_at"],
            }
            for r in self.invites.values()
            if r["status"] == "pending" and (r["invited_email"] or "").lower() == email.lower()
        ]

    def accept_invite(
        self, *, user_id, user_email, token_digest=None, invite_id=None, github_profile=None
    ) -> dict:
        row = None
        for r in self.invites.values():
            if token_digest and r["token_digest"] == token_digest:
                row = r
                break
            if invite_id and r["id"] == invite_id:
                row = r
                break
        if row is None:
            raise AuthFailure("invite_not_found", 404)
        if row["status"] != "pending" or row["expires_at"] <= datetime.now(UTC):
            raise AuthFailure("invite_expired_or_used", 410)
        if row["invited_email"] and row["invited_email"].lower() != user_email.lower():
            raise AuthFailure("invite_email_mismatch", 403)
        if user_id == self.owner_id:
            raise AuthFailure("already_project_owner", 409)
        if github_profile is not None:
            u = self._u(user_id)
            self.users[user_id] = User(
                u.id,
                u.email,
                u.display_name,
                u.password_hash,
                verified=u.verified,
                enabled=u.enabled,
                github_login=github_profile[0],
                github_user_id=github_profile[1],
                github_avatar_url=github_profile[2],
            )
        self.members[user_id] = {
            "user_id": user_id,
            "status": "active",
            "github_login_override": None,
            "github_user_id_override": None,
            "watch_paths": [],
            "joined_at": datetime.now(UTC),
        }
        row["status"] = "accepted"
        return {
            "project_id": self.project_id,
            "project_title": self.project_title,
            "role": "member",
        }

    def update_member_github(
        self, owner_id, project_id, member_id, github_login_override, github_user_id_override
    ):
        m = self.members.get(member_id)
        if not m or m["status"] != "active":
            raise AuthFailure("member_not_found", 404)
        m["github_login_override"] = github_login_override
        m["github_user_id_override"] = github_user_id_override

    def revoke_member(self, owner_id, project_id, member_id):
        m = self.members.get(member_id)
        if not m or m["status"] != "active":
            raise AuthFailure("member_not_found", 404)
        m["status"] = "removed"

    def update_watch_paths(self, owner_id, project_id, actor_id, role, paths):
        if role == "owner":
            self.owner_watch_paths = list(paths)
            return list(paths)
        m = self.members.get(actor_id)
        if not m or m["status"] != "active":
            raise AuthFailure("member_not_found", 404)
        m["watch_paths"] = list(paths)
        return list(paths)

    def active_projects_for_repository(self, repository_url):
        if repository_url.lower() == self.repository_url.lower():
            return [(self.owner_id, self.project_id)]
        return []

    def save_commit_notification(
        self,
        *,
        owner_id,
        project_id,
        branch,
        base_commit,
        target_commit,
        commits,
        summary,
        summary_digest,
    ):
        for existing in self.notifications.values():
            if (
                existing["project_id"] == project_id
                and existing["branch"] == branch
                and existing["target_commit"] == target_commit
            ):
                return existing["id"]
        nid = str(uuid4())
        self.notifications[nid] = {
            "id": nid,
            "owner_id": owner_id,
            "project_id": project_id,
            "branch": branch,
            "base_commit": base_commit,
            "target_commit": target_commit,
            "commit_count": len(commits),
            "commits": commits,
            "summary": summary,
            "summary_digest": summary_digest,
            "ai_summary": None,
            "created_at": datetime.now(UTC),
        }
        return nid

    def get_commit_notification(self, owner_id, project_id, notification_id):
        row = self.notifications.get(notification_id)
        if not row or row["project_id"] != project_id:
            raise AuthFailure("notification_not_found", 404)
        return row

    def save_ai_summary(self, owner_id, project_id, notification_id, ai_summary):
        row = self.get_commit_notification(owner_id, project_id, notification_id)
        row["ai_summary"] = ai_summary

    def list_notifications_for_user(
        self, actor_id, *, project_id=None, unread_only=False, cursor=None, limit=21
    ):
        try:
            access = self.resolve_access(actor_id, self.project_id)
        except AuthFailure:
            return []
        if project_id and project_id != self.project_id:
            return []
        watch_paths = (
            self.owner_watch_paths
            if access.role == "owner"
            else self.members[actor_id]["watch_paths"]
        )
        rows = []
        for n in sorted(self.notifications.values(), key=lambda r: r["created_at"], reverse=True):
            read_at = self.reads.get((n["id"], actor_id))
            if unread_only and read_at is not None:
                continue
            rows.append(
                {
                    **n,
                    "project_title": self.project_title,
                    "repository_url": self.repository_url,
                    "your_role": access.role,
                    "my_watch_paths": list(watch_paths),
                    "read_at": read_at,
                }
            )
        return rows[:limit]

    def unread_counts(self, actor_id, email):
        unread = len(self.list_notifications_for_user(actor_id, unread_only=True))
        invites = len(self.list_pending_invites_for_email(email))
        return unread, invites

    def mark_read(self, actor_id, notification_id):
        if notification_id not in self.notifications:
            raise AuthFailure("notification_not_found", 404)
        self.resolve_access(actor_id, self.project_id)
        self.reads[(notification_id, actor_id)] = datetime.now(UTC)

    def mark_all_read(self, actor_id, project_id=None):
        for n in self.list_notifications_for_user(
            actor_id, project_id=project_id, unread_only=True
        ):
            self.reads[(n["id"], actor_id)] = datetime.now(UTC)


def _setup():
    owner = User(
        str(uuid4()),
        "owner@example.com",
        "Owner User",
        "hash",
        verified=True,
        enabled=True,
        github_login="KaiTrann",
        github_user_id=101,
    )
    member = User(
        str(uuid4()),
        "member@example.com",
        "Member User",
        "hash",
        verified=True,
        enabled=True,
        github_login="MemberGH",
        github_user_id=202,
    )
    outsider = User(
        str(uuid4()),
        "outsider@example.com",
        "Outsider",
        "hash",
        verified=True,
        enabled=True,
    )
    project_id = str(uuid4())
    store = FakeCollaborationStore(owner, member, outsider, project_id)
    ai_calls = []

    def fake_ai(sys_prompt, user_prompt, schema):
        ai_calls.append(user_prompt)
        return {
            "headline": "Cập nhật module xác thực và thông báo",
            "what_changed": ["Thêm endpoint cộng tác dự án"],
            "attention_areas": ["Phân quyền Owner và Member"],
            "suggested_checks": ["Kiểm tra mời thành viên và đọc thông báo"],
            "limitations": ["Dựa trên phân tích tĩnh."],
            "evidence_paths": ["backend/src/auth.py", "hallucinated/path.py"],
        }

    def fake_repo(_owner_id, _project_id):
        return RepositoryOverview(
            repository_url=store.repository_url,
            default_branch="main",
            commits=[
                RepositoryCommit(
                    sha="a" * 40,
                    message="feat: add collaboration feed",
                    date="2026-12-03T12:00:00Z",
                    parents=["b" * 40],
                    author_name="Member Real",
                    author_login="MemberGH",
                    author_github_id=202,
                )
            ],
        )

    service = CollaborationService(
        store,
        github_lookup=lambda login: (login, 999, "https://avatars.githubusercontent.com/u/999?v=4"),
        projects=SimpleNamespace(repository=fake_repo),
        ai_summarizer=fake_ai,
        ai_settings=SimpleNamespace(
            label="NVIDIA NIM",
            model="meta/llama-3.3-70b-instruct",
            identity="nvidia:meta/llama-3.3-70b-instruct",
        ),
    )
    actor_box = {"user": owner}
    app = create_app(
        mode="product",
        collaboration_service=service,
        auth_settings=AuthSettings("http://127.0.0.1:5173", b"x" * 32, True),
    )
    app.dependency_overrides[verified_owner] = lambda: actor_box["user"]
    app.dependency_overrides[product_csrf] = lambda: None
    return TestClient(app), store, service, actor_box, owner, member, outsider, project_id, ai_calls


def test_full_collaboration_invite_rbac_notifications_and_autosaved_ai_flow():
    client, store, _service, actor, owner, member, outsider, project_id, ai_calls = _setup()

    # 1. Outsider is completely denied (404)
    actor["user"] = outsider
    assert client.get(f"/api/v1/projects/{project_id}/members").status_code == 404
    assert client.get(f"/api/v1/notifications?project_id={project_id}").json()["items"] == []

    # 2. Owner creates email-targeted invite
    actor["user"] = owner
    inv_resp = client.post(
        f"/api/v1/projects/{project_id}/invites",
        json={"invited_email": "member@example.com"},
    )
    assert inv_resp.status_code == 201
    created_invite = inv_resp.json()
    assert created_invite["invite_token"]
    assert "/app/invites/accept?token=" in created_invite["invite_path"]

    # 3. Member sees pending invite in unread-count & invites/pending
    actor["user"] = member
    counts = client.get("/api/v1/notifications/unread-count").json()
    assert counts["pending_invites"] == 1
    assert counts["total_badge"] == 1
    pending = client.get("/api/v1/invites/pending").json()
    assert len(pending) == 1 and pending[0]["project_id"] == project_id

    # 4. Outsider cannot accept email-targeted invite (403)
    actor["user"] = outsider
    wrong = client.post("/api/v1/invites/accept", json={"token": created_invite["invite_token"]})
    assert wrong.status_code == 403 and wrong.json()["code"] == "invite_email_mismatch"

    # 5. Member accepts invite and replay fails (410)
    actor["user"] = member
    acc = client.post("/api/v1/invites/accept", json={"token": created_invite["invite_token"]})
    assert acc.status_code == 200 and acc.json()["role"] == "member"
    replay = client.post("/api/v1/invites/accept", json={"token": created_invite["invite_token"]})
    assert replay.status_code == 410

    # 6. RBAC: Member can read members, but CANNOT invite, override GitHub, or edit watch paths
    assert client.get(f"/api/v1/projects/{project_id}/members").status_code == 200
    assert client.post(f"/api/v1/projects/{project_id}/invites", json={}).status_code == 403
    assert (
        client.patch(
            f"/api/v1/projects/{project_id}/members/{member.id}",
            json={"github_profile": "SomeoneElse"},
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"/api/v1/projects/{project_id}/members/me/watch-paths",
            json={"paths": ["backend/src"]},
        ).status_code
        == 403
    )

    # Owner assigns watch paths to member
    actor["user"] = owner
    wp = client.put(
        f"/api/v1/projects/{project_id}/members/{member.id}/watch-paths",
        json={"paths": ["backend/src"]},
    )
    assert wp.status_code == 200 and wp.json()["paths"] == ["backend/src"]
    actor["user"] = member

    # 7. Publish commit batch (with static summary touching backend/src/auth.py)
    store.save_commit_notification(
        owner_id=owner.id,
        project_id=project_id,
        branch="main",
        base_commit="b" * 40,
        target_commit="a" * 40,
        commits=[
            {
                "sha": "a" * 40,
                "message": "fix(auth): tighten token checks",
                "date": "2026-12-03T12:00:00Z",
                "author_name": "Member Real",
                "author_login": "MemberGH",
                "author_github_id": 202,
            }
        ],
        summary={
            "coverage_status": "complete",
            "changed_file_count": 1,
            "total_added_lines": 12,
            "total_removed_lines": 3,
            "areas": [
                {"area": "backend/src", "file_count": 1, "added": 0, "modified": 1, "deleted": 0}
            ],
            "changed_paths": ["backend/src/auth.py"],
            "top_symbols": [
                {
                    "path": "backend/src/auth.py",
                    "name": "verify",
                    "kind": "function",
                    "change": "modified",
                }
            ],
            "direct_impact_paths": [],
            "indirect_impact_paths": [],
            "direct_impact_count": 0,
            "indirect_impact_count": 0,
            "unresolved_clue_count": 0,
            "source_roots": ["backend/src"],
            "limitations": [],
        },
        summary_digest="c" * 64,
    )

    # 8. Member sees notification attributed to themselves + touches_my_scope=True
    feed = client.get(f"/api/v1/notifications?project_id={project_id}&focus_only=true").json()
    assert len(feed["items"]) == 1
    item = feed["items"][0]
    assert item["touches_my_scope"] is True
    assert item["matched_reason"] == "direct_change"
    assert item["authors"][0]["display_name"] == "Member User"
    assert item["authors"][0]["attribution"] == "profile_link"
    nid = item["id"]

    # 9. Per-user read isolation: Member marks read -> Owner STILL sees unread=1
    assert client.post(f"/api/v1/notifications/{nid}/read", json={}).status_code == 204
    assert client.get("/api/v1/notifications/unread-count").json()["unread_notifications"] == 0
    actor["user"] = owner
    assert client.get("/api/v1/notifications/unread-count").json()["unread_notifications"] == 1

    # 10. Member CANNOT trigger AI summary; Owner CAN preview + generate (auto-saved!)
    actor["user"] = member
    assert (
        client.post(
            f"/api/v1/projects/{project_id}/notifications/{nid}/ai-preview", json={}
        ).status_code
        == 403
    )

    actor["user"] = owner
    preview = client.post(
        f"/api/v1/projects/{project_id}/notifications/{nid}/ai-preview", json={}
    ).json()
    assert preview["provider"] == "NVIDIA NIM"
    assert "backend/src/auth.py" in preview["files"]

    # Reject missing consent
    no_consent = client.post(
        f"/api/v1/projects/{project_id}/notifications/{nid}/ai-summary",
        json={
            "allow_metadata_egress": False,
            "context_hash": preview["context_hash"],
            "idempotency_key": "commit_digest_key_0",
        },
    )
    assert no_consent.status_code == 422

    # Reject stale context_hash
    stale = client.post(
        f"/api/v1/projects/{project_id}/notifications/{nid}/ai-summary",
        json={
            "allow_metadata_egress": True,
            "context_hash": "0" * 64,
            "idempotency_key": "commit_digest_key_1",
        },
    )
    assert stale.status_code == 409

    # Generate AI digest -> auto-saves -> filters hallucinated evidence path!
    gen = client.post(
        f"/api/v1/projects/{project_id}/notifications/{nid}/ai-summary",
        json={
            "allow_metadata_egress": True,
            "context_hash": preview["context_hash"],
            "idempotency_key": "commit_digest_key_1",
        },
    )
    assert gen.status_code == 200
    summary_data = gen.json()
    assert summary_data["headline"] == "Cập nhật module xác thực và thông báo"
    assert summary_data["evidence_paths"] == ["backend/src/auth.py"]
    assert len(ai_calls) == 1

    # Calling again returns auto-saved summary without invoking AI a second time!
    gen2 = client.post(
        f"/api/v1/projects/{project_id}/notifications/{nid}/ai-summary",
        json={
            "allow_metadata_egress": True,
            "context_hash": preview["context_hash"],
            "idempotency_key": "commit_digest_key_2",
        },
    )
    assert gen2.status_code == 200 and len(ai_calls) == 1

    # Member immediately reads the auto-saved AI summary!
    actor["user"] = member
    member_feed = client.get(f"/api/v1/notifications?project_id={project_id}").json()
    assert member_feed["items"][0]["ai_summary"]["headline"] == summary_data["headline"]

    # 11. Owner overrides member GitHub mapping & removes member
    actor["user"] = owner
    ov = client.patch(
        f"/api/v1/projects/{project_id}/members/{member.id}",
        json={"github_profile": "https://github.com/VerifiedMember"},
    )
    assert ov.status_code == 200
    updated_member = next(m for m in ov.json()["items"] if m["user_id"] == member.id)
    assert updated_member["github_login"] == "VerifiedMember"
    assert updated_member["github_source"] == "owner_mapped"

    rm = client.delete(f"/api/v1/projects/{project_id}/members/{member.id}")
    assert rm.status_code == 204
    actor["user"] = member
    assert client.get(f"/api/v1/projects/{project_id}/members").status_code == 404


def test_auth_profile_github_link_update_and_clear():
    uid = str(uuid4())
    state = {
        "user": User(uid, "u@example.com", "Old Name", "hash", verified=True, enabled=True),
    }

    class FakeTx:
        def session_user(self, _digest, _now):
            return state["user"]

        def touch_session(self, _sid):
            pass

        def set_name(self, _user_id, name):
            u = state["user"]
            state["user"] = User(
                u.id,
                u.email,
                name,
                u.password_hash,
                verified=u.verified,
                enabled=u.enabled,
                github_login=u.github_login,
                github_user_id=u.github_user_id,
                github_avatar_url=u.github_avatar_url,
            )

        def set_github_profile(self, _user_id, login, gid, avatar):
            u = state["user"]
            state["user"] = User(
                u.id,
                u.email,
                u.display_name,
                u.password_hash,
                verified=u.verified,
                enabled=u.enabled,
                github_login=login,
                github_user_id=gid,
                github_avatar_url=avatar,
            )

        def user_by_id(self, _user_id):
            return state["user"]

    class FakeAuthStore:
        @contextmanager
        def transaction(self):
            yield FakeTx()

    def lookup(login: str):
        if login == "missinguser":
            raise ValueError("github_user_not_found")
        return "KaiTrann", 12345, "https://avatars.githubusercontent.com/u/12345?v=4"

    svc = AuthService(FakeAuthStore(), None, None, lambda s: s, github_lookup=lookup)

    updated = svc.profile("session-token", "New Name", github_profile="https://github.com/KaiTrann")
    assert updated.display_name == "New Name"
    assert updated.github_login == "KaiTrann"
    assert updated.github_user_id == 12345

    cleared = svc.profile("session-token", "New Name", github_profile="")
    assert cleared.github_login is None and cleared.github_user_id is None

    with pytest.raises(AuthFailure, match="github_user_not_found"):
        svc.profile("session-token", "New Name", github_profile="missinguser")

    with pytest.raises(AuthFailure, match="invalid_github_username"):
        svc.profile("session-token", "New Name", github_profile="https://evil.com/KaiTrann")


def test_owner_can_assign_member_watch_paths_and_member_cannot_assign_others():
    client, _store, _service, actor, owner, member, _outsider, project_id, _ai_calls = _setup()

    # Owner invites and member joins
    created = client.post(
        f"/api/v1/projects/{project_id}/invites",
        json={"invited_email": member.email},
    )
    assert created.status_code == 201
    token = created.json()["invite_token"]
    actor["user"] = member
    assert client.post("/api/v1/invites/accept", json={"token": token}).status_code == 200

    # Owner assigns watch paths to member
    actor["user"] = owner
    res = client.put(
        f"/api/v1/projects/{project_id}/members/{member.id}/watch-paths",
        json={"paths": ["backend/src/smartregression/api"]},
    )
    assert res.status_code == 200
    assert res.json()["paths"] == ["backend/src/smartregression/api"]

    members_res = client.get(f"/api/v1/projects/{project_id}/members")
    assert members_res.status_code == 200
    member_entry = next(m for m in members_res.json()["items"] if m["user_id"] == member.id)
    assert member_entry["watch_paths"] == ["backend/src/smartregression/api"]

    # Member cannot edit watch paths (neither owner's nor their own)
    actor["user"] = member
    forbidden_owner = client.put(
        f"/api/v1/projects/{project_id}/members/{owner.id}/watch-paths",
        json={"paths": ["frontend/src"]},
    )
    assert forbidden_owner.status_code == 403

    forbidden_self = client.put(
        f"/api/v1/projects/{project_id}/members/{member.id}/watch-paths",
        json={"paths": ["frontend/src"]},
    )
    assert forbidden_self.status_code == 403

    forbidden_me = client.put(
        f"/api/v1/projects/{project_id}/members/me/watch-paths",
        json={"paths": ["frontend/src"]},
    )
    assert forbidden_me.status_code == 403


def test_invite_requires_registered_non_member_account():
    client, _store, _service, actor, owner, member, _outsider, project_id, _ai_calls = _setup()
    actor["user"] = owner

    # Empty email is rejected (422)
    empty_res = client.post(f"/api/v1/projects/{project_id}/invites", json={})
    assert empty_res.status_code == 422
    assert empty_res.json()["code"] == "invite_email_required"

    # Unregistered email (e.g. abc@gmail.com) is rejected (404)
    unregistered = client.post(
        f"/api/v1/projects/{project_id}/invites",
        json={"invited_email": "abc@gmail.com"},
    )
    assert unregistered.status_code == 404
    assert unregistered.json()["code"] == "invite_user_not_found"

    # Owner cannot invite themselves (409)
    self_inv = client.post(
        f"/api/v1/projects/{project_id}/invites",
        json={"invited_email": owner.email},
    )
    assert self_inv.status_code == 409
    assert self_inv.json()["code"] == "already_project_owner"

    # Valid registered user succeeds (201)
    ok = client.post(
        f"/api/v1/projects/{project_id}/invites",
        json={"invited_email": member.email},
    )
    assert ok.status_code == 201

    # Duplicate pending invite for same email is rejected (409)
    dup = client.post(
        f"/api/v1/projects/{project_id}/invites",
        json={"invited_email": member.email},
    )
    assert dup.status_code == 409
    assert dup.json()["code"] == "invite_already_pending"

    # Once member accepts, inviting them again is rejected (409 already_project_member)
    actor["user"] = member
    assert (
        client.post("/api/v1/invites/accept", json={"token": ok.json()["invite_token"]}).status_code
        == 200
    )
    actor["user"] = owner
    already = client.post(
        f"/api/v1/projects/{project_id}/invites",
        json={"invited_email": member.email},
    )
    assert already.status_code == 409
    assert already.json()["code"] == "already_project_member"


def test_watch_options_returns_architecture_services_and_supports_service_tokens():
    from smartregression.core.architecture_system import discover_system
    from smartregression.core.collaboration import match_watch_paths_detailed

    _client, _store, service, _actor, owner, _member, _outsider, project_id, _ai_calls = _setup()
    sha = "a" * 40
    files = {
        "docker-compose.yml": """
services:
  web-client:
    build: ./web-client
  api-gateway:
    build: ./api-gateway
    depends_on: [course-service, payment-service]
    environment:
      COURSE_SERVICE_URL: http://course-service:3001
      PAYMENT_SERVICE_URL: http://payment-service:3002
  course-service:
    build: ./course-service
    depends_on: [course-db-mysql, rabbitmq]
  payment-service:
    build: ./payment-service
    depends_on: [payment-db-mysql, rabbitmq]
  course-db-mysql:
    image: mysql:8
  payment-db-mysql:
    image: mysql:8
  rabbitmq:
    image: rabbitmq:3-management
""",
        "web-client/package.json": '{"name": "web-client", "dependencies": {"react": "^18.0.0"}}',
        "web-client/src/App.jsx": (
            'import React from "react";\n'
            'import { createRoot } from "react-dom/client";\n'
            'createRoot(document.getElementById("root")).render(React.createElement("main"));\n'
        ),
        "api-gateway/package.json": '{"name": "api-gateway", "dependencies": {"express": "^4.18"}}',
        "api-gateway/src/index.js": 'const express = require("express");\nconst app = express();\n',
        "course-service/package.json": (
            '{"name": "course-service", "dependencies": {"express": "^4.18", "amqplib": "^0.10"}}'
        ),
        "course-service/src/server.js": (
            'const express = require("express");\n'
            'const amqp = require("amqplib");\n'
            "const app = express();\n"
            'async function pub() { return amqp.connect("amqp://rabbitmq"); }\n'
            "module.exports = { app, pub };\n"
        ),
        "payment-service/package.json": (
            '{"name": "payment-service", "dependencies": {"express": "^4.18", "amqplib": "^0.10"}}'
        ),
        "payment-service/src/server.js": (
            'const express = require("express");\n'
            'const amqp = require("amqplib");\n'
            "const app = express();\n"
            'async function pub() { return amqp.connect("amqp://rabbitmq"); }\n'
            "module.exports = { app, pub };\n"
        ),
    }
    doc = discover_system("https://github.com/org/lms", sha, files)
    manifest_entries = [{"path": p, "kind": "file"} for p in files]
    manifest = {".system-manifest": {"tree": {"entries": manifest_entries}}}
    fake_arch = SimpleNamespace(
        store=SimpleNamespace(
            records=lambda *_a, **_kw: manifest,
            document=lambda *_a, **_kw: doc,
        )
    )

    view = service.list_watch_scope_options(owner.id, project_id, system_architecture=fake_arch)
    assert view.architecture_ready is True
    labels = {s.label: s for s in view.services}
    assert {"web-client", "api-gateway", "course-service", "payment-service"} <= set(labels)
    assert labels["course-service"].watch_path == "course-service"
    assert labels["course-service"].path_kind == "directory"
    assert labels["RabbitMQ"].watch_path == "@service/rabbitmq"
    assert labels["RabbitMQ"].path_kind == "service"

    # Saving both directory-mapped service and @service/ token works cleanly
    saved = service.update_member_watch_paths(
        owner.id, project_id, owner.id, ["course-service", "@service/rabbitmq"]
    )
    assert saved == ["course-service", "@service/rabbitmq"]

    # Matching works for both real directory and @service/ token
    touches, matched, _files, _reason, _strength = match_watch_paths_detailed(
        ["infra/rabbitmq/definitions.json"],
        [],
        [],
        ["@service/rabbitmq"],
    )
    assert touches is True
    assert matched == ["@service/rabbitmq"]


def test_legacy_notification_dynamically_alerts_cross_service_member():
    from smartregression.core.collaboration import summarize_commit_batch

    client, store, service, actor, owner, member, _outsider, project_id, _ai_calls = _setup()
    actor["user"] = owner
    inv = client.post(
        f"/api/v1/projects/{project_id}/invites", json={"invited_email": member.email}
    )
    assert inv.status_code == 201
    actor["user"] = member
    assert (
        client.post(
            "/api/v1/invites/accept", json={"token": inv.json()["invite_token"]}
        ).status_code
        == 200
    )

    # Member watches cart-service (HTTP/REST caller, no changed or AST-imported files)
    service.update_member_watch_paths(owner.id, project_id, member.id, ["cart-service"])
    service.update_member_watch_paths(owner.id, project_id, owner.id, ["product-service"])

    sha = "b" * 40
    # Persist a legacy notification whose stored summary has NO cross_service_scopes yet
    summary, digest = summarize_commit_batch(
        changes=[{"path": "product-service/src/routes/products.ts", "change": "modified"}],
        direct_paths=["product-service/src/index.ts"],
        coverage_status="complete",
    )
    summary.pop("cross_service_scopes", None)
    store.save_commit_notification(
        owner_id=owner.id,
        project_id=project_id,
        branch="main",
        base_commit="c" * 40,
        target_commit=sha,
        commits=[
            {
                "sha": sha,
                "message": "Merge pull request #2",
                "author_name": owner.display_name,
                "author_login": owner.github_login,
            }
        ],
        summary=summary,
        summary_digest=digest,
    )

    # Wire repository_jobs capable of computing service impact dynamically
    cached_impact = (
        {
            "base": "c" * 40,
            "changes": [{"path": "product-service/src/routes/products.ts", "change": "modified"}],
            "impact": {"direct": ["product-service/src/index.ts"], "indirect": []},
            "impacted_files": [],
        },
        None,
    )
    service.repository_jobs = SimpleNamespace(
        store=SimpleNamespace(latest_impact_result=lambda *_a, **_kw: cached_impact),
        _compute_service_impact_overview_raw=lambda *_a, **_kw: (
            {
                "cross_service_impacts": [
                    {
                        "label": "cart-service",
                        "watch_path": "cart-service",
                        "category": "backend",
                        "role": "caller",
                        "confidence": "high",
                        "reasons": ["Gọi HTTP/REST vào product-service vừa thay đổi"],
                        "evidence_paths": ["cart-service/src/clients/productClient.js"],
                    }
                ]
            },
            cached_impact[0],
            "c" * 40,
        ),
    )

    actor["user"] = member
    counts = client.get("/api/v1/notifications/unread-count")
    assert counts.status_code == 200
    assert counts.json()["focus_unread"] == 1

    notifs = client.get("/api/v1/notifications?focus_only=true")
    assert notifs.status_code == 200
    items = notifs.json()["items"]
    assert len(items) == 1
    assert items[0]["touches_my_scope"] is True
    assert items[0]["matched_watch_paths"] == ["cart-service"]
    assert items[0]["matched_strength"] == "high"
    assert items[0]["cross_service_reasons"] == ["Gọi HTTP/REST vào product-service vừa thay đổi"]

    team_status = client.get(f"/api/v1/projects/{project_id}/commits/{sha}/impact-status")
    assert team_status.status_code == 200
    by_name = {m["display_name"]: m for m in team_status.json()["affected_members"]}
    assert member.display_name in by_name
    assert by_name[member.display_name]["cross_service_count"] == 1
    assert team_status.json()["unaffected_member_count"] == 0
