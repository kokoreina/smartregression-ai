"""Add purged flag to web_projects so trash items can be permanently removed."""

from alembic import op

revision = "20261205_30"
down_revision = "20261205_29"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "ALTER TABLE smartregression.web_projects "
        "ADD COLUMN IF NOT EXISTS purged BOOLEAN NOT NULL DEFAULT FALSE"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_web_projects_owner_deleted_purged "
        "ON smartregression.web_projects (owner_id, deleted, purged, created_at DESC, id DESC)"
    )


def downgrade():
    raise RuntimeError("forward_only_migration_restore_backup")
