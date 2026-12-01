"""Operator-controlled local AI grants beyond the original acceptance campaign.

No existing grants, usage or ledger rows are updated. Runtime cannot grant quota.
"""

from alembic import op

revision = "20261128_18"
down_revision = "20261123_17"
branch_labels = None
depends_on = None


def upgrade():
    for table in ("web_ai_campaigns", "web_ai_grants"):
        for column, maximum in (("max_calls", 1000), ("cap_micro_usd", 20000000)):
            name = f"{table}_{column}_check"
            op.execute(f"ALTER TABLE smartregression.{table} DROP CONSTRAINT {name}")
            op.execute(
                f"ALTER TABLE smartregression.{table} ADD CONSTRAINT {name} "
                f"CHECK ({column} BETWEEN 1 AND {maximum})"
            )
    for column, maximum in (("campaign_call", 1000), ("batch", 200)):
        name = f"web_ai_requests_{column}_check"
        op.execute(f"ALTER TABLE smartregression.web_ai_requests DROP CONSTRAINT {name}")
        op.execute(
            f"ALTER TABLE smartregression.web_ai_requests ADD CONSTRAINT {name} "
            f"CHECK ({column} BETWEEN 1 AND {maximum})"
        )


def downgrade():
    raise RuntimeError("forward_only_migration_restore_backup")
