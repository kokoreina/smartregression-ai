"""Metadata/cache queue is independent of source analysis and its accounting."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID


def add_repository_sync_tables(metadata):
    sa.Table(
        "web_repository_metadata",
        metadata,
        sa.Column("repository_url", sa.Text, primary_key=True),
        sa.Column("payload", JSONB),
        sa.Column("payload_digest", sa.Text),
        sa.Column("last_checked_at", sa.DateTime(timezone=True)),
        sa.Column("last_success_at", sa.DateTime(timezone=True)),
        sa.Column(
            "next_check_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column("error_code", sa.Text),
    )
    sa.Table(
        "web_repository_sync_checks",
        metadata,
        sa.Column("id", UUID, primary_key=True),
        sa.Column(
            "repository_url",
            sa.Text,
            sa.ForeignKey(
                "smartregression.web_repository_metadata.repository_url",
                ondelete="RESTRICT",
                onupdate="RESTRICT",
            ),
            nullable=False,
        ),
        sa.Column("status", sa.Text, nullable=False),
        sa.Column("automatic", sa.Boolean, nullable=False),
        sa.Column("lease", UUID),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("error_code", sa.Text),
        sa.CheckConstraint("status IN ('queued','running','completed','failed')"),
    )
    sa.Index(
        "uq_repository_metadata_active",
        metadata.tables["smartregression.web_repository_sync_checks"].c.repository_url,
        unique=True,
        postgresql_where=sa.text("status IN ('queued','running')"),
    )
    sa.Table(
        "web_github_rate_limits",
        metadata,
        sa.Column("bucket", sa.Text, primary_key=True),
        sa.Column("remaining", sa.Integer),
        sa.Column("limit", sa.Integer),
        sa.Column("reset_at", sa.DateTime(timezone=True)),
        sa.Column("blocked_until", sa.DateTime(timezone=True)),
        sa.Column("error_code", sa.Text),
        sa.Column("secondary_failures", sa.Integer, nullable=False, server_default="0"),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.CheckConstraint("remaining IS NULL OR remaining>=0"),
    )
