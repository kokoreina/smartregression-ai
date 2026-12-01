"""Additive architecture source, orchestration and immutable document storage."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID


def add_architecture_tables(metadata):
    for name in (
        "web_architecture_jobs",
        "web_architecture_sources",
        "web_architecture_documents",
        "web_architecture_job_steps",
    ):
        common = [
            sa.Column("owner_id", UUID, nullable=False),
            sa.Column("project_id", UUID, nullable=False),
            sa.ForeignKeyConstraint(
                ["owner_id", "project_id"],
                ["smartregression.web_projects.owner_id", "smartregression.web_projects.id"],
                ondelete="RESTRICT",
                onupdate="RESTRICT",
            ),
        ]
        if name.endswith("jobs"):
            fields = [
                sa.Column("id", UUID, primary_key=True),
                sa.Column("commit", sa.Text, nullable=False),
                sa.Column("idempotency_key", sa.Text, nullable=False),
                sa.Column("input_digest", sa.Text, nullable=False),
                sa.Column("status", sa.Text, nullable=False),
                sa.Column("phase", sa.Text, nullable=False),
                sa.Column("processed", sa.Integer, nullable=False, server_default="0"),
                sa.Column("total", sa.Integer, nullable=False, server_default="0"),
                sa.Column("error_code", sa.Text),
                sa.Column("lease", UUID),
                sa.Column("lease_until", sa.DateTime(timezone=True)),
                sa.Column("request", JSONB, nullable=False),
                sa.Column(
                    "profile", sa.Text, nullable=False, server_default="system-architecture/1"
                ),
                sa.Column("progress", JSONB, nullable=False, server_default="{}"),
                sa.UniqueConstraint("owner_id", "project_id", "idempotency_key"),
                sa.UniqueConstraint("owner_id", "project_id", "id"),
                sa.CheckConstraint(
                    "status IN ('queued','running','completed','partial','failed','interrupted')"
                ),
                sa.CheckConstraint("processed>=0 AND total>=processed"),
            ]
        elif name.endswith("job_steps"):
            fields = [
                sa.Column("job_id", UUID, primary_key=True),
                sa.Column("ordinal", sa.Integer, primary_key=True),
                sa.Column("ai_request_id", UUID),
                sa.Column("payload", JSONB),
                sa.Column("payload_digest", sa.Text),
                sa.ForeignKeyConstraint(
                    ["owner_id", "project_id", "job_id"],
                    [
                        "smartregression.web_architecture_jobs.owner_id",
                        "smartregression.web_architecture_jobs.project_id",
                        "smartregression.web_architecture_jobs.id",
                    ],
                    ondelete="RESTRICT",
                    onupdate="RESTRICT",
                ),
                sa.ForeignKeyConstraint(
                    ["ai_request_id"],
                    ["smartregression.web_ai_requests.id"],
                    ondelete="RESTRICT",
                    onupdate="RESTRICT",
                ),
            ]
        else:
            common[0].primary_key = common[1].primary_key = True
            fields = [
                sa.Column("commit", sa.Text, primary_key=True),
                sa.Column("profile", sa.Text, primary_key=True),
                sa.Column("key", sa.Text, primary_key=True),
                sa.Column("payload", JSONB, nullable=False),
                sa.Column("payload_digest", sa.Text, nullable=False),
            ]
        sa.Table(
            name,
            metadata,
            *common,
            *fields,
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
        )
    sa.Table(
        "web_architecture_consents",
        metadata,
        sa.Column("id", UUID, primary_key=True),
        sa.Column("owner_id", UUID, nullable=False),
        sa.Column("project_id", UUID, nullable=False),
        sa.Column("commit", sa.Text, nullable=False),
        sa.Column("profile", sa.Text, nullable=False),
        sa.Column("context_hash", sa.Text, nullable=False),
        sa.Column("manifest", JSONB, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["owner_id", "project_id"],
            ["smartregression.web_projects.owner_id", "smartregression.web_projects.id"],
            ondelete="RESTRICT",
            onupdate="RESTRICT",
        ),
    )
