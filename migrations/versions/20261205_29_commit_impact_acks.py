"""Add 2-way commit impact acknowledgement table for affected module owners."""

from alembic import op

revision = "20261205_29"
down_revision = "20261204_28"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        CREATE TABLE smartregression.web_commit_impact_acks (
            owner_id UUID NOT NULL,
            project_id UUID NOT NULL,
            target_commit TEXT NOT NULL,
            user_id UUID NOT NULL,
            status TEXT NOT NULL,
            note TEXT DEFAULT '' NOT NULL,
            matched_watch_paths JSONB DEFAULT '[]'::jsonb NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
            PRIMARY KEY (owner_id, project_id, target_commit, user_id),
            FOREIGN KEY(owner_id, project_id)
                REFERENCES smartregression.web_projects (owner_id, id)
                ON DELETE RESTRICT ON UPDATE RESTRICT,
            FOREIGN KEY(user_id)
                REFERENCES smartregression.web_users (id)
                ON DELETE RESTRICT ON UPDATE RESTRICT,
            CHECK (target_commit ~ '^[0-9a-f]{40}$'),
            CHECK (status IN ('verified_safe','needs_discussion')),
            CHECK (length(note) <= 500),
            CHECK (
                jsonb_typeof(matched_watch_paths)='array' AND
                jsonb_array_length(matched_watch_paths)<=20
            )
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_commit_impact_acks_project_commit "
        "ON smartregression.web_commit_impact_acks "
        "(owner_id, project_id, target_commit)"
    )


def downgrade():
    raise RuntimeError("forward_only_migration_restore_backup")
