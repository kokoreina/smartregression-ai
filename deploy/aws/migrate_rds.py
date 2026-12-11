"""Isolated AWS RDS migration and least-privilege runtime role bootstrapper.

Run this script strictly as a one-off release job (e.g., via AWS Systems Manager
inside an EC2 backend instance) — never inside FastAPI application startup.
Credentials are read solely from environment variables injected from AWS Secrets
Manager and are never logged.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import psycopg
from alembic import command
from alembic.config import Config
from psycopg import sql

from smartregression.adapters.storage.config import load_database_settings
from smartregression.adapters.storage.connection import database_engine
from smartregression.adapters.storage.runtime_grants import apply_web_runtime_grants

_ROLE_PATTERN = re.compile(r"^[a-z][a-z0-9_]{2,62}$")


def _resolve_alembic_ini() -> Path:
    candidates = [
        Path("/app/alembic.ini"),
        Path(__file__).resolve().parents[2] / "alembic.ini",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("alembic_ini_not_found")


def _validated_runtime_role() -> str:
    role = os.environ.get("SMARTREGRESSION_RUNTIME_DB_USER", "smartregression_web_runtime").strip()
    if not _ROLE_PATTERN.fullmatch(role):
        raise ValueError("invalid_runtime_db_role")
    return role


def main() -> None:
    settings = load_database_settings(migration=True)
    options = settings.url

    if not options.host or not options.host.endswith(".rds.amazonaws.com"):
        raise ValueError("aws_rds_host_required")
    if options.query.get("sslmode") != "verify-full" or not options.query.get("sslrootcert"):
        raise ValueError("rds_tls_verify_full_required")

    runtime_password = os.environ.get("SMARTREGRESSION_RUNTIME_DB_PASSWORD", "")
    if len(runtime_password) < 16:
        raise ValueError("runtime_db_password_missing_or_weak")

    role = _validated_runtime_role()

    with psycopg.connect(
        host=options.host,
        port=options.port or 5432,
        dbname=options.database,
        user=options.username,
        password=options.password,
        sslmode="verify-full",
        sslrootcert=str(options.query["sslrootcert"]),
    ) as connection:
        exists = connection.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)
        ).fetchone()
        if not exists:
            connection.execute(
                sql.SQL(
                    "CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE"
                ).format(sql.Identifier(role), sql.Literal(runtime_password))
            )
        else:
            connection.execute(
                sql.SQL(
                    "ALTER ROLE {} WITH LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE"
                ).format(sql.Identifier(role), sql.Literal(runtime_password))
            )

    alembic_ini = _resolve_alembic_ini()
    with database_engine(settings) as engine:
        with engine.connect() as connection:
            config = Config(str(alembic_ini))
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        with engine.begin() as connection:
            apply_web_runtime_grants(connection, role)

    print(
        json.dumps(
            {
                "migrated": True,
                "runtime_ddl": False,
                "runtime_role": role,
                "scope": "aws rds postgresql",
            }
        )
    )


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("AWS RDS migration failed; private details withheld.") from None
