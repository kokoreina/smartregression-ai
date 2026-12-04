"""Project membership, invites, shared commit notifications and per-user read state."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID


def add_collaboration_tables(metadata):
    def project_fk():
        return sa.ForeignKeyConstraint(
            ["owner_id", "project_id"],
            ["smartregression.web_projects.owner_id", "smartregression.web_projects.id"],
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        )

    def user_fk(column):
        return sa.ForeignKeyConstraint(
            [column],
            ["smartregression.web_users.id"],
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        )

    def timestamp(name="created_at"):
        return sa.Column(
            name,
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        )

    members = sa.Table(
        "web_project_members",
        metadata,
        sa.Column("project_id", UUID, primary_key=True),
        sa.Column("user_id", UUID, primary_key=True),
        sa.Column("owner_id", UUID, nullable=False),
        sa.Column("role", sa.Text, nullable=False, server_default=sa.text("'member'")),
        sa.Column("status", sa.Text, nullable=False, server_default=sa.text("'active'")),
        sa.Column("github_login_override", sa.Text),
        sa.Column("github_user_id_override", sa.BigInteger),
        sa.Column("watch_paths", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("invited_by", UUID, nullable=False),
        timestamp("joined_at"),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        project_fk(),
        user_fk("user_id"),
        user_fk("invited_by"),
        sa.CheckConstraint("role IN ('owner','member')"),
        sa.CheckConstraint("status IN ('active','revoked')"),
        sa.CheckConstraint(
            "github_login_override IS NULL OR "
            "github_login_override ~ '^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$'"
        ),
        sa.CheckConstraint("github_user_id_override IS NULL OR github_user_id_override > 0"),
        sa.CheckConstraint(
            "jsonb_typeof(watch_paths)='array' AND jsonb_array_length(watch_paths)<=20"
        ),
    )
    sa.Index(
        "ix_project_members_user_active",
        members.c.user_id,
        members.c.status,
        members.c.project_id,
    )
    sa.Index(
        "ix_project_members_owner_project",
        members.c.owner_id,
        members.c.project_id,
        members.c.status,
    )

    invites = sa.Table(
        "web_project_invites",
        metadata,
        sa.Column("id", UUID, primary_key=True),
        sa.Column("owner_id", UUID, nullable=False),
        sa.Column("project_id", UUID, nullable=False),
        sa.Column("invited_email", sa.Text),
        sa.Column("token_digest", sa.Text, nullable=False, unique=True),
        sa.Column("invited_by", UUID, nullable=False),
        sa.Column("status", sa.Text, nullable=False, server_default=sa.text("'pending'")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_by", UUID),
        sa.Column("accepted_at", sa.DateTime(timezone=True)),
        timestamp(),
        project_fk(),
        user_fk("invited_by"),
        user_fk("accepted_by"),
        sa.CheckConstraint("invited_email IS NULL OR invited_email = lower(btrim(invited_email))"),
        sa.CheckConstraint("token_digest ~ '^[0-9a-f]{64}$'"),
        sa.CheckConstraint("status IN ('pending','accepted','revoked','expired')"),
    )
    sa.Index(
        "ix_project_invites_project_status",
        invites.c.owner_id,
        invites.c.project_id,
        invites.c.status,
        invites.c.created_at.desc(),
    )
    sa.Index(
        "ix_project_invites_email_pending",
        invites.c.invited_email,
        invites.c.status,
    )

    notifications = sa.Table(
        "web_commit_notifications",
        metadata,
        sa.Column("id", UUID, primary_key=True),
        sa.Column("owner_id", UUID, nullable=False),
        sa.Column("project_id", UUID, nullable=False),
        sa.Column("branch", sa.Text, nullable=False),
        sa.Column("base_commit", sa.Text),
        sa.Column("target_commit", sa.Text, nullable=False),
        sa.Column("commit_count", sa.Integer, nullable=False, server_default=sa.text("1")),
        sa.Column("commits", JSONB, nullable=False),
        sa.Column("summary", JSONB, nullable=False),
        sa.Column("summary_digest", sa.Text, nullable=False),
        sa.Column("ai_summary", JSONB),
        timestamp(),
        project_fk(),
        sa.UniqueConstraint("owner_id", "project_id", "target_commit"),
        sa.CheckConstraint("length(branch) BETWEEN 1 AND 200"),
        sa.CheckConstraint("base_commit IS NULL OR base_commit ~ '^[0-9a-f]{40}$'"),
        sa.CheckConstraint("target_commit ~ '^[0-9a-f]{40}$'"),
        sa.CheckConstraint("commit_count BETWEEN 1 AND 50"),
        sa.CheckConstraint(
            "jsonb_typeof(commits)='array' AND jsonb_array_length(commits) BETWEEN 1 AND 20"
        ),
        sa.CheckConstraint(
            "jsonb_typeof(summary)='object' AND octet_length(summary::text)<=262144"
        ),
        sa.CheckConstraint("summary_digest ~ '^[0-9a-f]{64}$'"),
        sa.CheckConstraint(
            "ai_summary IS NULL OR "
            "(jsonb_typeof(ai_summary)='object' AND octet_length(ai_summary::text)<=65536)"
        ),
    )
    sa.Index(
        "ix_commit_notifications_project_created",
        notifications.c.owner_id,
        notifications.c.project_id,
        notifications.c.created_at.desc(),
        notifications.c.id.desc(),
    )

    reads = sa.Table(
        "web_commit_notification_reads",
        metadata,
        sa.Column(
            "notification_id",
            UUID,
            sa.ForeignKey(
                "smartregression.web_commit_notifications.id",
                ondelete="RESTRICT",
                onupdate="RESTRICT",
            ),
            primary_key=True,
        ),
        sa.Column(
            "user_id",
            UUID,
            sa.ForeignKey(
                "smartregression.web_users.id",
                ondelete="RESTRICT",
                onupdate="RESTRICT",
            ),
            primary_key=True,
        ),
        timestamp("read_at"),
    )
    sa.Index("ix_commit_notification_reads_user", reads.c.user_id, reads.c.read_at.desc())

    acks = sa.Table(
        "web_commit_impact_acks",
        metadata,
        sa.Column("owner_id", UUID, nullable=False, primary_key=True),
        sa.Column("project_id", UUID, nullable=False, primary_key=True),
        sa.Column("target_commit", sa.Text, nullable=False, primary_key=True),
        sa.Column("user_id", UUID, nullable=False, primary_key=True),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("note", sa.Text, nullable=False, server_default=sa.text("''")),
        sa.Column(
            "matched_watch_paths",
            JSONB,
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        timestamp("updated_at"),
        project_fk(),
        user_fk("user_id"),
        sa.CheckConstraint("target_commit ~ '^[0-9a-f]{40}$'"),
        sa.CheckConstraint("status IN ('verified_safe','needs_discussion')"),
        sa.CheckConstraint("length(note) <= 500"),
        sa.CheckConstraint(
            "jsonb_typeof(matched_watch_paths)='array' "
            "AND jsonb_array_length(matched_watch_paths)<=20"
        ),
    )
    sa.Index(
        "ix_commit_impact_acks_project_commit",
        acks.c.owner_id,
        acks.c.project_id,
        acks.c.target_commit,
    )
