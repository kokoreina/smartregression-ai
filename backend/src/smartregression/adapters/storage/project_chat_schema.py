"""Additive chat storage: no foreign key to the Python/JS impact snapshot."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID


def add_project_chat_tables(metadata):
    for name in ("contexts", "threads", "consents", "messages"):
        fields = [
            sa.Column("id", UUID, primary_key=True),
            sa.Column("owner_id", UUID, nullable=False),
            sa.Column("project_id", UUID, nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("now()"),
            ),
            sa.ForeignKeyConstraint(
                ["owner_id", "project_id"],
                ["smartregression.web_projects.owner_id", "smartregression.web_projects.id"],
                ondelete="RESTRICT",
                onupdate="RESTRICT",
            ),
            sa.UniqueConstraint("owner_id", "project_id", "id"),
        ]
        if name != "messages":
            fields += [
                sa.Column("commit", sa.Text, nullable=False),
                sa.Column("context_hash", sa.Text, nullable=False),
            ]
        if name == "contexts":
            fields += [
                sa.Column("manifest", JSONB, nullable=False),
                sa.UniqueConstraint("owner_id", "project_id", "commit", "context_hash"),
            ]
        elif name == "consents":
            fields += [
                sa.Column("allow_source", sa.Boolean, nullable=False),
                sa.Column("revoked_at", sa.DateTime(timezone=True)),
            ]
        elif name == "threads":
            fields += [
                sa.Column("title", sa.Text, nullable=False),
                sa.Column("idempotency_key", sa.Text, nullable=False),
                sa.UniqueConstraint("owner_id", "project_id", "idempotency_key"),
            ]
        else:
            fields += [
                sa.Column("thread_id", UUID, nullable=False),
                sa.Column("consent_id", UUID, nullable=False),
                sa.Column("question", sa.Text, nullable=False),
                sa.Column("input_digest", sa.Text, nullable=False),
                sa.Column("idempotency_key", sa.Text, nullable=False),
                sa.Column(
                    "ai_id",
                    UUID,
                    sa.ForeignKey(
                        ("smartregression.web_ai_requests.id"),
                        ondelete=("RESTRICT"),
                        onupdate=("RESTRICT"),
                    ),
                    nullable=False,
                ),
                sa.Column("answer", JSONB),
                sa.Column("error_code", sa.Text),
                sa.Column("evidence", JSONB, nullable=False),
                sa.ForeignKeyConstraint(
                    ["owner_id", "project_id", "thread_id"],
                    [
                        "smartregression.web_chat_threads.owner_id",
                        "smartregression.web_chat_threads.project_id",
                        "smartregression.web_chat_threads.id",
                    ],
                    ondelete="RESTRICT",
                    onupdate="RESTRICT",
                ),
                sa.ForeignKeyConstraint(
                    ["owner_id", "project_id", "consent_id"],
                    [
                        "smartregression.web_chat_consents.owner_id",
                        "smartregression.web_chat_consents.project_id",
                        "smartregression.web_chat_consents.id",
                    ],
                    ondelete="RESTRICT",
                    onupdate="RESTRICT",
                ),
                sa.UniqueConstraint("owner_id", "project_id", "thread_id", "idempotency_key"),
                sa.CheckConstraint("length(question) BETWEEN 1 AND 2000"),
            ]
        sa.Table("web_chat_" + name, metadata, *fields)
