"""Add shared per-impact AI explanations table."""

from alembic import op

revision = "20261204_28"
down_revision = "20261204_27"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        CREATE TABLE smartregression.web_impact_explanations (
            id UUID NOT NULL,
            owner_id UUID NOT NULL,
            project_id UUID NOT NULL,
            target_commit TEXT NOT NULL,
            base_commit_key TEXT NOT NULL,
            source_path TEXT NOT NULL,
            impacted_path TEXT NOT NULL,
            context_hash TEXT NOT NULL,
            provider TEXT NOT NULL,
            model TEXT NOT NULL,
            ai_request_id UUID,
            explanation JSONB NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
            PRIMARY KEY (id),
            UNIQUE (
                owner_id,
                project_id,
                target_commit,
                base_commit_key,
                source_path,
                impacted_path
            ),
            FOREIGN KEY(owner_id, project_id)
                REFERENCES smartregression.web_projects (owner_id, id)
                ON DELETE RESTRICT ON UPDATE RESTRICT,
            CHECK (target_commit ~ '^[0-9a-f]{40}$'),
            CHECK (base_commit_key = '' OR base_commit_key ~ '^[0-9a-f]{40}$'),
            CHECK (length(source_path) BETWEEN 1 AND 1024),
            CHECK (length(impacted_path) BETWEEN 1 AND 1024),
            CHECK (context_hash ~ '^[0-9a-f]{64}$'),
            CHECK (length(provider) BETWEEN 1 AND 80),
            CHECK (length(model) BETWEEN 1 AND 120),
            CHECK (
                jsonb_typeof(explanation)='object' AND
                octet_length(explanation::text)<=131072
            )
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_impact_explanations_lookup "
        "ON smartregression.web_impact_explanations "
        "(owner_id, project_id, target_commit, base_commit_key)"
    )


def downgrade():
    raise RuntimeError("forward_only_migration_restore_backup")
