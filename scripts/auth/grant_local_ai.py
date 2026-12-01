"""Operator-only local grant. Never edits historical grants/requests or provider billing."""

import argparse

from owned_database import owned_database
from sqlalchemy import text

from smartregression.adapters.storage.config import DatabaseSettings
from smartregression.adapters.storage.connection import database_engine
from smartregression.auth_config import web_environment


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--campaign", default="local-chatbot-20261128")
    parser.add_argument("--calls", type=int, default=1000)
    args = parser.parse_args()
    import re

    if not re.fullmatch(r"local-[a-z0-9-]{1,65}", args.campaign) or not 1 <= args.calls <= 1000:
        raise ValueError("invalid_local_grant")
    url, _ = owned_database()
    email = web_environment()["SMARTREGRESSION_SMTP_USERNAME"].strip().lower()
    capacity = args.calls * 20000
    with database_engine(DatabaseSettings(url, allow_loopback_test=True)) as engine:
        with engine.begin() as conn:
            conn.execute(text("SELECT pg_advisory_xact_lock(741031)"))
            owner = conn.scalar(
                text(
                    "SELECT id FROM smartregression.web_users "
                    "WHERE email=:email AND verified AND enabled FOR UPDATE"
                ),
                {"email": email},
            )
            if owner is None:
                raise ValueError("verified_configured_account_required")
            conn.execute(
                text(
                    "INSERT INTO smartregression.web_ai_campaigns(id,max_calls,cap_micro_usd) "
                    "VALUES(:id,:calls,:cap) ON CONFLICT(id) DO NOTHING"
                ),
                {"id": args.campaign, "calls": args.calls, "cap": capacity},
            )
            campaign = conn.execute(
                text(
                    "SELECT max_calls,cap_micro_usd FROM "
                    "smartregression.web_ai_campaigns WHERE id=:id"
                ),
                {"id": args.campaign},
            ).one()
            if tuple(campaign) != (args.calls, capacity):
                raise ValueError("existing_grant_mismatch")
            existing = conn.execute(
                text(
                    "SELECT owner_id,max_calls,cap_micro_usd FROM "
                    "smartregression.web_ai_grants WHERE campaign_id=:id"
                ),
                {"id": args.campaign},
            ).all()
            if any(tuple(row) != (owner, args.calls, capacity) for row in existing):
                raise ValueError("existing_grant_mismatch")
            conn.execute(
                text(
                    "INSERT INTO smartregression.web_ai_grants"
                    "(campaign_id,owner_id,max_calls,cap_micro_usd) VALUES(:id,:owner,:calls,:cap) "
                    "ON CONFLICT(campaign_id,owner_id) DO NOTHING"
                ),
                {"id": args.campaign, "owner": owner, "calls": args.calls, "cap": capacity},
            )
    print(
        f"Local operator grant ready: {args.calls} attempts; historical ledgers unchanged. "
        "This does not change Google's rate limits, free tier or billing settings."
    )


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("Local grant failed; private details withheld.") from None
