"""Real PostgreSQL tests for project collaboration, GitHub attribution & commit notifications."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import text

from smartregression.adapters.storage.auth_store import PostgresAuthStore
from smartregression.adapters.storage.collaboration_store import PostgresCollaborationStore
from smartregression.adapters.storage.project_store import PostgresProjectStore
from smartregression.application.auth import AuthFailure
from smartregression.application.collaboration import CollaborationService
from smartregression.application.projects import ProjectService
from smartregression.contracts.collaboration import (
    CommitDigestAiGenerate,
    ImpactAckUpdate,
    InviteAcceptInput,
    ProjectInviteCreate,
)
from smartregression.contracts.projects import ProjectCreate


@pytest.fixture
def collab_env(migrated):
    owner_engine, runtime, _ = migrated
    owner_id, member_id, outsider_id = str(uuid4()), str(uuid4()), str(uuid4())
    owner_email = f"owner-{owner_id[:8]}@example.com"
    member_email = f"member-{member_id[:8]}@example.com"
    outsider_email = f"outsider-{outsider_id[:8]}@example.com"
    with owner_engine.begin() as conn:
        for uid, email, name in (
            (owner_id, owner_email, "Owner Real"),
            (member_id, member_email, "Member Real"),
            (outsider_id, outsider_email, "Outsider Real"),
        ):
            conn.execute(
                text(
                    "INSERT INTO smartregression.web_users "
                    "(id, email, display_name, password_hash, verified) "
                    "VALUES (:id, :email, :name, 'unused', true)"
                ),
                {"id": uid, "email": email, "name": name},
            )
    auth_store = PostgresAuthStore(runtime)
    projects = ProjectService(PostgresProjectStore(runtime), lambda url: None)
    project = projects.create(
        owner_id,
        ProjectCreate(
            title="Collab Storage Test",
            repository_url=f"https://github.com/collab-org/repo-{owner_id[:8]}",
        ),
    )
    ai_calls: list[str] = []

    def fake_ai(_sys, user_prompt, _schema):
        ai_calls.append(user_prompt)
        return {
            "headline": "Cập nhật API cộng tác và thông báo",
            "what_changed": ["Thêm endpoint mời thành viên và đọc nhật ký commit"],
            "attention_areas": ["Kiểm tra quyền Owner/Member"],
            "suggested_checks": ["Chạy test tích hợp phân quyền"],
            "limitations": ["Phân tích tĩnh chưa chạy test runtime."],
            "evidence_paths": ["backend/src/api.py"],
        }

    collab = CollaborationService(
        PostgresCollaborationStore(runtime),
        github_lookup=lambda login: (
            login,
            4242 if login.lower() == "membergh" else 9001,
            "https://avatars.githubusercontent.com/u/4242?v=4",
        ),
        projects=projects,
        ai_summarizer=fake_ai,
        ai_settings=SimpleNamespace(
            label="NVIDIA NIM",
            model="meta/llama-3.3-70b-instruct",
            identity="nvidia:meta/llama-3.3-70b-instruct",
        ),
    )
    return {
        "auth_store": auth_store,
        "projects": projects,
        "project": project,
        "collab": collab,
        "owner": (owner_id, owner_email),
        "member": (member_id, member_email),
        "outsider": (outsider_id, outsider_email),
        "ai_calls": ai_calls,
    }


def test_real_postgres_collaboration_lifecycle_and_per_user_reads(collab_env):
    auth_store: PostgresAuthStore = collab_env["auth_store"]
    projects: ProjectService = collab_env["projects"]
    project = collab_env["project"]
    pid = str(project.id)
    collab: CollaborationService = collab_env["collab"]
    owner_id, owner_email = collab_env["owner"]
    member_id, member_email = collab_env["member"]
    outsider_id, outsider_email = collab_env["outsider"]

    # 1. User sets GitHub profile link in PostgresAuthStore
    with auth_store.transaction() as tx:
        tx.set_github_profile(
            member_id, "MemberGH", 4242, "https://avatars.githubusercontent.com/u/4242?v=4"
        )
        loaded = tx.user_by_id(member_id)
        assert loaded is not None and loaded.github_login == "MemberGH"
        assert loaded.github_user_id == 4242

    # 2. Owner creates email-bound invite; Member sees it in pending invites & badge count
    created = collab.create_invite(owner_id, pid, ProjectInviteCreate(invited_email=member_email))
    assert created.invite_token
    counts = collab.unread_counts(member_id, member_email)
    assert counts.pending_invites == 1 and counts.total_badge == 1
    assert len(collab.list_pending_invites(member_email)) == 1

    # 3. Outsider cannot accept email-bound invite (403)
    with pytest.raises(AuthFailure, match="invite_email_mismatch"):
        collab.accept_invite(
            outsider_id, outsider_email, InviteAcceptInput(token=created.invite_token)
        )

    # 4. Member accepts invite; token replay fails (410)
    accepted = collab.accept_invite(
        member_id, member_email, InviteAcceptInput(token=created.invite_token)
    )
    assert str(accepted.project_id) == pid and accepted.role == "member"
    with pytest.raises(AuthFailure, match="invite_invalid_or_expired"):
        collab.accept_invite(member_id, member_email, InviteAcceptInput(token=created.invite_token))

    # 5. ProjectStore RBAC: Member sees shared project in list/get_accessible, NOT owner-only get()
    member_projects = projects.list(member_id).items
    assert len(member_projects) == 1
    assert member_projects[0].access_role == "member"
    assert member_projects[0].owner_display_name == "Owner Real"
    accessible = projects.get_accessible(member_id, pid)
    assert accessible.access_role == "member"
    with pytest.raises(AuthFailure) as err:
        projects.get(member_id, pid)
    assert err.value.status == 404

    # 6. Member sets watch_paths; publish commit batch; verify attribution & touches_my_scope
    saved_paths = collab.update_my_watch_paths(member_id, pid, ["backend/src"])
    assert saved_paths == ["backend/src"]

    nid = collab.store.save_commit_notification(
        owner_id=owner_id,
        project_id=pid,
        branch="main",
        base_commit="1" * 40,
        target_commit="2" * 40,
        commits=[
            {
                "sha": "2" * 40,
                "message": "feat: real pg collaboration",
                "date": datetime.now(UTC).isoformat(),
                "author_name": "Member Git",
                "author_login": "MemberGH",
                "author_github_id": 4242,
            }
        ],
        summary={
            "coverage_status": "complete",
            "changed_file_count": 1,
            "total_added_lines": 15,
            "total_removed_lines": 2,
            "areas": [
                {"area": "backend/src", "file_count": 1, "added": 0, "modified": 1, "deleted": 0}
            ],
            "changed_paths": ["backend/src/api.py"],
            "top_symbols": [],
            "direct_impact_paths": [],
            "indirect_impact_paths": [],
            "direct_impact_count": 0,
            "indirect_impact_count": 0,
            "unresolved_clue_count": 0,
            "source_roots": ["backend/src"],
            "limitations": [],
        },
        summary_digest="a" * 64,
    )
    assert nid is not None

    # Duplicate on same (owner, project, branch, target_commit) is ignored cleanly
    nid_dup = collab.store.save_commit_notification(
        owner_id=owner_id,
        project_id=pid,
        branch="main",
        base_commit="1" * 40,
        target_commit="2" * 40,
        commits=[{"sha": "2" * 40, "message": "dup", "date": datetime.now(UTC).isoformat()}],
        summary={"coverage_status": "metadata_only", "changed_file_count": 0},
        summary_digest="b" * 64,
    )
    assert nid_dup is None

    # Member sees notification touching watch path & attributed via profile_link
    feed = collab.list_notifications(member_id, project_id=pid, focus_only=True)
    assert len(feed.items) == 1
    item = feed.items[0]
    assert item.touches_my_scope is True
    assert item.matched_reason == "direct_change"
    assert item.authors[0].display_name == "Member Real"
    assert item.authors[0].attribution == "profile_link"

    # 7. Per-user read isolation in PostgreSQL
    collab.mark_read(member_id, nid)
    assert collab.unread_counts(member_id, member_email).unread_notifications == 0
    assert collab.unread_counts(owner_id, owner_email).unread_notifications == 1

    # 8. Owner generates shared AI summary -> auto-saved in DB -> Member reads it without AI call
    preview = collab.ai_summary_preview(owner_id, pid, nid)
    generated = collab.generate_ai_summary(
        owner_id,
        pid,
        nid,
        CommitDigestAiGenerate(
            context_hash=preview.context_hash,
            allow_metadata_egress=True,
            idempotency_key="pg_digest_test_1",
        ),
    )
    assert generated.headline == "Cập nhật API cộng tác và thông báo"
    assert len(collab_env["ai_calls"]) == 1
    member_feed_after = collab.list_notifications(member_id, project_id=pid)
    assert member_feed_after.items[0].ai_summary is not None
    assert member_feed_after.items[0].ai_summary.headline == generated.headline

    # 9. Member submits 2-way impact acknowledgement -> visible to owner & updates cleanly
    ack1 = collab.set_commit_impact_ack(
        member_id,
        pid,
        "2" * 40,
        ImpactAckUpdate(status="needs_discussion", note="Cần kiểm tra tham số API mới"),
    )
    assert ack1.status == "needs_discussion"
    assert ack1.note == "Cần kiểm tra tham số API mới"
    team_status = collab.get_commit_impact_team_status(owner_id, pid, "2" * 40)
    affected_member = next(m for m in team_status.affected_members if str(m.user_id) == member_id)
    assert affected_member.ack_status == "needs_discussion"
    assert affected_member.ack_note == "Cần kiểm tra tham số API mới"

    # Updating ack to verified_safe overwrites cleanly in PostgreSQL
    ack2 = collab.set_commit_impact_ack(
        member_id,
        pid,
        "2" * 40,
        ImpactAckUpdate(status="verified_safe", note=""),
    )
    assert ack2.status == "verified_safe"
    feed_after_ack = collab.list_notifications(owner_id, project_id=pid)
    m_on_feed = next(
        m for m in feed_after_ack.items[0].affected_members if str(m.user_id) == member_id
    )
    assert m_on_feed.ack_status == "verified_safe"

    # 10. Owner overrides member GitHub mapping -> attribution switches to owner_mapped
    updated_members = collab.update_member_github(
        owner_id, pid, member_id, "https://github.com/VerifiedMember"
    )
    m_view = next(m for m in updated_members.items if str(m.user_id) == member_id)
    assert m_view.github_login == "VerifiedMember"
    assert m_view.github_source == "owner_mapped"

    # 10. Revoking member immediately removes access
    collab.remove_member(owner_id, pid, member_id)
    with pytest.raises(AuthFailure) as revoked_err:
        collab.resolve_access(member_id, pid)
    assert revoked_err.value.status == 404
    assert projects.list(member_id).items == []


def test_expired_invite_cannot_be_accepted(collab_env):
    collab: CollaborationService = collab_env["collab"]
    pid = str(collab_env["project"].id)
    owner_id, _ = collab_env["owner"]
    member_id, member_email = collab_env["member"]

    collab.clock = lambda: datetime.now(UTC) - timedelta(days=10)
    expired = collab.create_invite(owner_id, pid, ProjectInviteCreate())
    collab.clock = lambda: datetime.now(UTC)
    with pytest.raises(AuthFailure, match="invite_invalid_or_expired"):
        collab.accept_invite(member_id, member_email, InviteAcceptInput(token=expired.invite_token))
