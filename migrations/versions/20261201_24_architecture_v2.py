"""Architecture v2: staged progress and snapshot-bound consent manifests."""

from alembic import op

revision = "20261201_24"
down_revision = "20261201_23"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "ALTER TABLE smartregression.web_architecture_jobs ADD COLUMN "
        "profile TEXT NOT NULL DEFAULT 'system-architecture/1', ADD "
        "COLUMN progress JSONB NOT NULL DEFAULT '{}'::jsonb"
    )
    op.execute("""CREATE TABLE smartregression.web_architecture_consents (
        id UUID PRIMARY KEY, owner_id UUID NOT NULL, project_id UUID NOT NULL,
        commit TEXT NOT NULL, profile TEXT NOT NULL, context_hash TEXT NOT NULL,
        manifest JSONB NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        expires_at TIMESTAMPTZ NOT NULL,
        FOREIGN KEY(owner_id,project_id) REFERENCES smartregression.web_projects(owner_id,id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
    )""")


def downgrade():
    op.execute("DROP TABLE smartregression.web_architecture_consents")
    op.execute(
        "ALTER TABLE smartregression.web_architecture_jobs DROP COLUMN "
        "profile, DROP COLUMN progress"
    )
