"""Add diagram caches and versioned view state without altering historical reports."""

from alembic import op

revision = "20261130_19"
down_revision = "20261128_18"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""CREATE TABLE smartregression.web_diagrams (
        owner_id uuid NOT NULL, project_id uuid NOT NULL,
        cache_key text NOT NULL CHECK(cache_key ~ '^[0-9a-f]{64}$'),
        payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),
        payload_digest text NOT NULL CHECK(payload_digest ~ '^[0-9a-f]{64}$'),
        updated_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(owner_id,project_id,cache_key),
        FOREIGN KEY(owner_id,project_id) REFERENCES smartregression.web_projects(owner_id,id)
        ON DELETE RESTRICT ON UPDATE RESTRICT)""")
    op.execute("""CREATE TABLE smartregression.web_diagram_states (
        owner_id uuid NOT NULL, project_id uuid NOT NULL,
        commit text NOT NULL CHECK(commit ~ '^[0-9a-f]{40}$'),
        mode text NOT NULL CHECK(mode IN ('structure','architecture','dependencies')),
        version integer NOT NULL CHECK(version>0),
        payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),
        updated_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(owner_id,project_id,commit,mode),
        FOREIGN KEY(owner_id,project_id) REFERENCES smartregression.web_projects(owner_id,id)
        ON DELETE RESTRICT ON UPDATE RESTRICT)""")


def downgrade():
    raise RuntimeError("forward_only_migration_restore_backup")
