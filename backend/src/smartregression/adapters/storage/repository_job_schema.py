"""Additive selected-source storage metadata; no connections on import."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID


def add_repository_job_tables(metadata):
    for name in ("web_repository_jobs", "web_repository_files", "web_architectures"):
        common = [
            sa.Column("owner_id", UUID, nullable=False),
            sa.Column("project_id", UUID, nullable=False),
            sa.Column("commit", sa.Text, nullable=False),
            sa.ForeignKeyConstraint(
                ["owner_id", "project_id"],
                ["smartregression.web_projects.owner_id", "smartregression.web_projects.id"],
                ondelete="RESTRICT",
                onupdate="RESTRICT",
            ),
        ]
        if name == "web_repository_jobs":
            cols = [
                sa.Column("id", UUID, primary_key=True),
                sa.Column("operation", sa.Text, nullable=False),
                sa.Column("base", sa.Text),
                sa.Column("input_digest", sa.Text, nullable=False),
                sa.Column("idempotency_key", sa.Text, nullable=False),
                sa.Column("status", sa.Text, nullable=False),
                sa.Column("phase", sa.Text, nullable=False),
                sa.Column("processed", sa.Integer, nullable=False, server_default="0"),
                sa.Column("total", sa.Integer, nullable=False, server_default="0"),
                sa.Column("error_code", sa.Text),
                sa.Column("result", JSONB),
                sa.Column("lease", UUID),
                sa.Column("lease_until", sa.DateTime(timezone=True)),
                sa.UniqueConstraint("owner_id", "project_id", "idempotency_key"),
                sa.CheckConstraint("operation IN ('index','changes')"),
                sa.CheckConstraint(
                    "status IN "
                    "('queued','reading','parsing','summarizing','completed','partial','int"
                    "errupted','failed')"
                ),
                sa.CheckConstraint("processed>=0 AND total>=0 AND processed<=total"),
            ]
        elif name == "web_repository_files":
            common[0].primary_key = True
            common[1].primary_key = True
            common[2].primary_key = True
            cols = [
                sa.Column("profile", sa.Text, primary_key=True),
                sa.Column("path", sa.Text, primary_key=True),
                sa.Column("blob_sha", sa.Text, nullable=False),
                sa.Column("payload", JSONB, nullable=False),
                sa.Column("payload_digest", sa.Text, nullable=False),
            ]
        else:
            common[0].primary_key = True
            common[1].primary_key = True
            common[2].primary_key = True
            cols = [
                sa.Column("context_hash", sa.Text, primary_key=True),
                sa.Column("origin", sa.Text, primary_key=True),
                sa.Column("payload", JSONB, nullable=False),
                sa.Column("payload_digest", sa.Text, nullable=False),
            ]
        sa.Table(
            name,
            metadata,
            *common,
            *cols,
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
            sa.CheckConstraint("commit ~ '^[0-9a-f]{40}$'"),
        )
