"""Metadata counterpart of the additive diagram migration."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID


def add_diagram_tables(metadata):
    for name in ("web_diagrams", "web_diagram_states"):
        cache = name == "web_diagrams"
        sa.Table(
            name,
            metadata,
            sa.Column("owner_id", UUID, primary_key=True),
            sa.Column("project_id", UUID, primary_key=True),
            *(
                [
                    sa.Column("cache_key", sa.Text, primary_key=True),
                    sa.Column("payload_digest", sa.Text, nullable=False),
                ]
                if cache
                else [
                    sa.Column("commit", sa.Text, primary_key=True),
                    sa.Column("mode", sa.Text, primary_key=True),
                    sa.Column("version", sa.Integer, nullable=False),
                ]
            ),
            sa.Column("payload", JSONB, nullable=False),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
            sa.ForeignKeyConstraint(
                ["owner_id", "project_id"],
                ["smartregression.web_projects.owner_id", "smartregression.web_projects.id"],
                ondelete="RESTRICT",
                onupdate="RESTRICT",
            ),
            sa.CheckConstraint("jsonb_typeof(payload)='object'"),
            *(
                [
                    sa.CheckConstraint("cache_key ~ '^[0-9a-f]{64}$'"),
                    sa.CheckConstraint("payload_digest ~ '^[0-9a-f]{64}$'"),
                ]
                if cache
                else [
                    sa.CheckConstraint("commit ~ '^[0-9a-f]{40}$'"),
                    sa.CheckConstraint("mode IN ('structure','architecture','dependencies')"),
                    sa.CheckConstraint("version>0"),
                ]
            ),
        )
