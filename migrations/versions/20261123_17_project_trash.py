"""Reversible project trash; preserve reports, evidence, quota and original archive state."""

from alembic import op

revision = "20261123_17"
down_revision = "20261119_16"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "ALTER TABLE smartregression.web_projects ADD COLUMN deleted BOOLEAN NOT NULL DEFAULT FALSE"
    )


def downgrade():
    raise RuntimeError("forward_only_migration_restore_backup")
