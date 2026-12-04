"""Add github_verified column to web_users for GitHub OAuth verification."""

from alembic import op

revision = "20261204_27"
down_revision = "20261203_26"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        ALTER TABLE smartregression.web_users
            ADD COLUMN github_verified BOOLEAN NOT NULL DEFAULT FALSE,
            ADD CHECK (
                NOT github_verified OR
                (github_login IS NOT NULL AND github_user_id IS NOT NULL)
            )
        """
    )


def downgrade():
    op.execute(
        """
        ALTER TABLE smartregression.web_users
            DROP COLUMN IF EXISTS github_verified
        """
    )
