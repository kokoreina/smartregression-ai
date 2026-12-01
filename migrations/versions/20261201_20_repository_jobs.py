"""Selected-source background work and evidence-backed semantic architecture."""

from alembic import op

revision = "20261201_20"
down_revision = "20261130_19"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
CREATE TABLE smartregression.web_repository_jobs (
	owner_id UUID NOT NULL,

	project_id UUID NOT NULL,

	commit TEXT NOT NULL,

	id UUID NOT NULL,

	operation TEXT NOT NULL,

	base TEXT,

	input_digest TEXT NOT NULL,

	idempotency_key TEXT NOT NULL,

	status TEXT NOT NULL,

	phase TEXT NOT NULL,

	processed INTEGER DEFAULT '0' NOT NULL,

	total INTEGER DEFAULT '0' NOT NULL,

	error_code TEXT,

	result JSONB,

	lease UUID,

	lease_until TIMESTAMP WITH TIME ZONE,

	created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,

	updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,

	PRIMARY KEY (id),

	FOREIGN KEY(owner_id,
         project_id) REFERENCES smartregression.web_projects (owner_id,
         id) ON DELETE RESTRICT ON UPDATE RESTRICT,

	UNIQUE (owner_id,
         project_id,
         idempotency_key),

	CHECK (operation IN ('index',
        'changes')),

	CHECK (status IN ('queued',
        'reading',
        'parsing',
        'summarizing',
        'completed',
        'partial',
        'interrupted',
        'failed')),

	CHECK (processed>=0 AND total>=0 AND processed<=total),

	CHECK (commit ~ '^[0-9a-f]{40}$')
)

""")
    op.execute("""
CREATE TABLE smartregression.web_repository_files (
	owner_id UUID NOT NULL,

	project_id UUID NOT NULL,

	commit TEXT NOT NULL,

	profile TEXT NOT NULL,

	path TEXT NOT NULL,

	blob_sha TEXT NOT NULL,

	payload JSONB NOT NULL,

	payload_digest TEXT NOT NULL,

	created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,

	updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,

	PRIMARY KEY (owner_id,
         project_id,
         commit,
         profile,
         path),

	FOREIGN KEY(owner_id,
         project_id) REFERENCES smartregression.web_projects (owner_id,
         id) ON DELETE RESTRICT ON UPDATE RESTRICT,

	CHECK (commit ~ '^[0-9a-f]{40}$')
)

""")
    op.execute("""
CREATE TABLE smartregression.web_architectures (
	owner_id UUID NOT NULL,

	project_id UUID NOT NULL,

	commit TEXT NOT NULL,

	context_hash TEXT NOT NULL,

	origin TEXT NOT NULL,

	payload JSONB NOT NULL,

	payload_digest TEXT NOT NULL,

	created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,

	updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,

	PRIMARY KEY (owner_id,
         project_id,
         commit,
         context_hash,
         origin),

	FOREIGN KEY(owner_id,
         project_id) REFERENCES smartregression.web_projects (owner_id,
         id) ON DELETE RESTRICT ON UPDATE RESTRICT,

	CHECK (commit ~ '^[0-9a-f]{40}$')
)

""")
    op.execute(
        "ALTER TABLE smartregression.web_ai_requests DROP CONSTRAINT ck_web_ai_assistant_actions"
    )
    op.execute(
        "ALTER TABLE smartregression.web_ai_requests ADD CONSTRAINT ck_web_ai_assistant"
        "_actions CHECK(action IN ('commit','hypothesis','reading_guide','search','file"
        "','folder',"
        "'overview','chat','changes','architecture'))"
    )


def downgrade():
    raise RuntimeError("forward_only_migration_restore_backup")
