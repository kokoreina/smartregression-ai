"""System architecture: additive immutable documents and checkpointed jobs."""

from alembic import op

revision = "20261201_23"
down_revision = "20261201_22"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
CREATE TABLE smartregression.web_architecture_jobs (
	owner_id UUID NOT NULL,
	project_id UUID NOT NULL,
	id UUID NOT NULL,
	commit TEXT NOT NULL,
	idempotency_key TEXT NOT NULL,
	input_digest TEXT NOT NULL,
	status TEXT NOT NULL,
	phase TEXT NOT NULL,
	processed INTEGER DEFAULT '0' NOT NULL,
	total INTEGER DEFAULT '0' NOT NULL,
	error_code TEXT,
	lease UUID,
	lease_until TIMESTAMP WITH TIME ZONE,
	request JSONB NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(owner_id, project_id)
        REFERENCES smartregression.web_projects (owner_id, id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
	UNIQUE (owner_id, project_id, idempotency_key),
	UNIQUE (owner_id, project_id, id),
	CHECK (status IN ('queued','running','completed','partial','failed','interrupted')),
	CHECK (processed>=0 AND total>=processed)
)
""")
    op.execute("""
CREATE TABLE smartregression.web_architecture_sources (
	owner_id UUID NOT NULL,
	project_id UUID NOT NULL,
	commit TEXT NOT NULL,
	profile TEXT NOT NULL,
	key TEXT NOT NULL,
	payload JSONB NOT NULL,
	payload_digest TEXT NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
	PRIMARY KEY (owner_id, project_id, commit, profile, key),
	FOREIGN KEY(owner_id, project_id)
        REFERENCES smartregression.web_projects (owner_id, id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
)
""")
    op.execute("""
CREATE TABLE smartregression.web_architecture_documents (
	owner_id UUID NOT NULL,
	project_id UUID NOT NULL,
	commit TEXT NOT NULL,
	profile TEXT NOT NULL,
	key TEXT NOT NULL,
	payload JSONB NOT NULL,
	payload_digest TEXT NOT NULL,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
	PRIMARY KEY (owner_id, project_id, commit, profile, key),
	FOREIGN KEY(owner_id, project_id)
        REFERENCES smartregression.web_projects (owner_id, id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
)
""")
    op.execute("""
CREATE TABLE smartregression.web_architecture_job_steps (
	owner_id UUID NOT NULL,
	project_id UUID NOT NULL,
	job_id UUID NOT NULL,
	ordinal INTEGER NOT NULL,
	ai_request_id UUID,
	payload JSONB,
	payload_digest TEXT,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
	PRIMARY KEY (job_id, ordinal),
	FOREIGN KEY(owner_id, project_id)
        REFERENCES smartregression.web_projects (owner_id, id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
	FOREIGN KEY(owner_id, project_id, job_id)
        REFERENCES smartregression.web_architecture_jobs (owner_id, project_id, id)
        ON DELETE RESTRICT ON UPDATE RESTRICT,
	FOREIGN KEY(ai_request_id)
        REFERENCES smartregression.web_ai_requests (id)
        ON DELETE RESTRICT ON UPDATE RESTRICT
)
""")


def downgrade():
    op.execute("DROP TABLE smartregression.web_architecture_job_steps")
    op.execute("DROP TABLE smartregression.web_architecture_documents")
    op.execute("DROP TABLE smartregression.web_architecture_sources")
    op.execute("DROP TABLE smartregression.web_architecture_jobs")
