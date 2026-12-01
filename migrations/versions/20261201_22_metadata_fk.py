"""Match immutable metadata identity's explicit FK update restriction."""

from alembic import op

revision = "20261201_22"
down_revision = "20261201_21"
branch_labels = None
depends_on = None


def replace_fk(onupdate=None):
    op.drop_constraint(
        "web_repository_sync_checks_repository_url_fkey",
        "web_repository_sync_checks",
        schema="smartregression",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "web_repository_sync_checks_repository_url_fkey",
        "web_repository_sync_checks",
        "web_repository_metadata",
        ["repository_url"],
        ["repository_url"],
        source_schema="smartregression",
        referent_schema="smartregression",
        ondelete="RESTRICT",
        onupdate=onupdate,
    )


def upgrade():
    replace_fk("RESTRICT")


def downgrade():
    replace_fk()
