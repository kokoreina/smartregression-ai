"""Durable public metadata freshness and shared GitHub access coordination."""

from alembic import op

revision = "20261201_21"
down_revision = "20261201_20"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
CREATE TABLE smartregression.web_repository_metadata (
	repository_url TEXT NOT NULL,
	payload JSONB,
	payload_digest TEXT,
	last_checked_at TIMESTAMP WITH TIME ZONE,
	last_success_at TIMESTAMP WITH TIME ZONE,
	next_check_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
	error_code TEXT,
	PRIMARY KEY (repository_url)
)

""")
    op.execute("""
CREATE TABLE smartregression.web_repository_sync_checks (
	id UUID NOT NULL,
	repository_url TEXT NOT NULL,
	status TEXT NOT NULL,
	automatic BOOLEAN NOT NULL,
	lease UUID,
	lease_until TIMESTAMP WITH TIME ZONE,
	created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
	finished_at TIMESTAMP WITH TIME ZONE,
	error_code TEXT,
	PRIMARY KEY (id),
	CHECK (status IN ('queued','running','completed','failed')),
	FOREIGN KEY(repository_url) REFERENCES smartregression.web_repository_metadata (repository_url)
    ON DELETE RESTRICT
)

""")
    op.execute("""CREATE UNIQUE INDEX uq_repository_metadata_active
ON smartregression.web_repository_sync_checks (repository_url)
WHERE status IN ('queued','running')""")
    op.execute("""
CREATE TABLE smartregression.web_github_rate_limits (
	bucket TEXT NOT NULL,
	remaining INTEGER,
	"limit" INTEGER,
	reset_at TIMESTAMP WITH TIME ZONE,
	blocked_until TIMESTAMP WITH TIME ZONE,
	error_code TEXT,
	secondary_failures INTEGER DEFAULT '0' NOT NULL,
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
	PRIMARY KEY (bucket),
	CHECK (remaining IS NULL OR remaining>=0)
)

""")


def downgrade():
    op.execute("DROP TABLE smartregression.web_github_rate_limits")
    op.execute("DROP TABLE smartregression.web_repository_sync_checks")
    op.execute("DROP TABLE smartregression.web_repository_metadata")
