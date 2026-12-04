"""Project membership, invites, shared commit notifications and GitHub profile link."""

from alembic import op

revision = "20261203_26"
down_revision = "20261202_25"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        ALTER TABLE smartregression.web_users
            ADD COLUMN github_login TEXT,
            ADD COLUMN github_user_id BIGINT,
            ADD COLUMN github_avatar_url TEXT,
            ADD CHECK (
                github_login IS NULL OR
                github_login ~ '^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$'
            ),
            ADD CHECK (github_user_id IS NULL OR github_user_id > 0),
            ADD CHECK (
                github_avatar_url IS NULL OR
                (length(github_avatar_url) <= 300 AND
                 github_avatar_url LIKE 'https://avatars.githubusercontent.com/%')
            )
        """
    )
    op.execute(
        """
        CREATE TABLE smartregression.web_project_members (
            project_id UUID NOT NULL,
            user_id UUID NOT NULL,
            owner_id UUID NOT NULL,
            role TEXT DEFAULT 'member' NOT NULL,
            status TEXT DEFAULT 'active' NOT NULL,
            github_login_override TEXT,
            github_user_id_override BIGINT,
            watch_paths JSONB DEFAULT '[]'::jsonb NOT NULL,
            invited_by UUID NOT NULL,
            joined_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
            revoked_at TIMESTAMP WITH TIME ZONE,
            PRIMARY KEY (project_id, user_id),
            FOREIGN KEY(owner_id, project_id)
                REFERENCES smartregression.web_projects (owner_id, id)
                ON DELETE RESTRICT ON UPDATE RESTRICT,
            FOREIGN KEY(user_id)
                REFERENCES smartregression.web_users (id)
                ON DELETE RESTRICT ON UPDATE RESTRICT,
            FOREIGN KEY(invited_by)
                REFERENCES smartregression.web_users (id)
                ON DELETE RESTRICT ON UPDATE RESTRICT,
            CHECK (role IN ('owner','member')),
            CHECK (status IN ('active','revoked')),
            CHECK (
                github_login_override IS NULL OR
                github_login_override ~ '^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$'
            ),
            CHECK (github_user_id_override IS NULL OR github_user_id_override > 0),
            CHECK (jsonb_typeof(watch_paths)='array' AND jsonb_array_length(watch_paths)<=20)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_project_members_user_active ON smartregression.web_project_members "
        "(user_id, status, project_id)"
    )
    op.execute(
        "CREATE INDEX ix_project_members_owner_project ON smartregression.web_project_members "
        "(owner_id, project_id, status)"
    )
    op.execute(
        """
        CREATE TABLE smartregression.web_project_invites (
            id UUID NOT NULL,
            owner_id UUID NOT NULL,
            project_id UUID NOT NULL,
            invited_email TEXT,
            token_digest TEXT NOT NULL,
            invited_by UUID NOT NULL,
            status TEXT DEFAULT 'pending' NOT NULL,
            expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
            accepted_by UUID,
            accepted_at TIMESTAMP WITH TIME ZONE,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
            PRIMARY KEY (id),
            UNIQUE (token_digest),
            FOREIGN KEY(owner_id, project_id)
                REFERENCES smartregression.web_projects (owner_id, id)
                ON DELETE RESTRICT ON UPDATE RESTRICT,
            FOREIGN KEY(invited_by)
                REFERENCES smartregression.web_users (id)
                ON DELETE RESTRICT ON UPDATE RESTRICT,
            FOREIGN KEY(accepted_by)
                REFERENCES smartregression.web_users (id)
                ON DELETE RESTRICT ON UPDATE RESTRICT,
            CHECK (invited_email IS NULL OR invited_email = lower(btrim(invited_email))),
            CHECK (token_digest ~ '^[0-9a-f]{64}$'),
            CHECK (status IN ('pending','accepted','revoked','expired'))
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_project_invites_project_status ON smartregression.web_project_invites "
        "(owner_id, project_id, status, created_at DESC)"
    )
    op.execute(
        "CREATE INDEX ix_project_invites_email_pending ON smartregression.web_project_invites "
        "(invited_email, status)"
    )
    op.execute(
        """
        CREATE TABLE smartregression.web_commit_notifications (
            id UUID NOT NULL,
            owner_id UUID NOT NULL,
            project_id UUID NOT NULL,
            branch TEXT NOT NULL,
            base_commit TEXT,
            target_commit TEXT NOT NULL,
            commit_count INTEGER DEFAULT 1 NOT NULL,
            commits JSONB NOT NULL,
            summary JSONB NOT NULL,
            summary_digest TEXT NOT NULL,
            ai_summary JSONB,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
            PRIMARY KEY (id),
            UNIQUE (owner_id, project_id, target_commit),
            FOREIGN KEY(owner_id, project_id)
                REFERENCES smartregression.web_projects (owner_id, id)
                ON DELETE RESTRICT ON UPDATE RESTRICT,
            CHECK (length(branch) BETWEEN 1 AND 200),
            CHECK (base_commit IS NULL OR base_commit ~ '^[0-9a-f]{40}$'),
            CHECK (target_commit ~ '^[0-9a-f]{40}$'),
            CHECK (commit_count BETWEEN 1 AND 50),
            CHECK (
                jsonb_typeof(commits)='array' AND
                jsonb_array_length(commits) BETWEEN 1 AND 20
            ),
            CHECK (
                jsonb_typeof(summary)='object' AND
                octet_length(summary::text)<=262144
            ),
            CHECK (summary_digest ~ '^[0-9a-f]{64}$'),
            CHECK (
                ai_summary IS NULL OR
                (jsonb_typeof(ai_summary)='object' AND
                 octet_length(ai_summary::text)<=65536)
            )
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_commit_notifications_project_created "
        "ON smartregression.web_commit_notifications "
        "(owner_id, project_id, created_at DESC, id DESC)"
    )
    op.execute(
        """
        CREATE TABLE smartregression.web_commit_notification_reads (
            notification_id UUID NOT NULL,
            user_id UUID NOT NULL,
            read_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
            PRIMARY KEY (notification_id, user_id),
            FOREIGN KEY(notification_id)
                REFERENCES smartregression.web_commit_notifications (id)
                ON DELETE RESTRICT ON UPDATE RESTRICT,
            FOREIGN KEY(user_id)
                REFERENCES smartregression.web_users (id)
                ON DELETE RESTRICT ON UPDATE RESTRICT
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_commit_notification_reads_user "
        "ON smartregression.web_commit_notification_reads (user_id, read_at DESC)"
    )


def downgrade():
    raise RuntimeError("forward_only_migration_restore_backup")
