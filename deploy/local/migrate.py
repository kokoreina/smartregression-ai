"""Explicit operator composition: migration role and least-privilege runtime role.

This command belongs to an isolated setup job, never backend startup. Arguments and
logs do not carry credentials. It only acts on the dedicated Compose database.
"""

import json
import os
from pathlib import Path

import psycopg
from alembic import command
from alembic.config import Config
from psycopg import sql

from smartregression.adapters.storage.config import load_database_settings
from smartregression.adapters.storage.connection import database_engine
from smartregression.adapters.storage.runtime_grants import apply_web_runtime_grants


def main():
    settings = load_database_settings(migration=True)
    if settings.url.host != "db" or settings.url.database != "smartregression_product":
        raise ValueError("compose_database_required")
    options = settings.url
    role = "smartregression_product_runtime"
    with psycopg.connect(
        host=options.host,
        dbname=options.database,
        user=options.username,
        password=options.password,
        sslmode="verify-full",
        sslrootcert=options.query["sslrootcert"],
    ) as connection:
        exists = connection.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (role,)).fetchone()
        if not exists:
            connection.execute(
                sql.SQL(
                    "CREATE ROLE {} LOGIN PASSWORD {} NOSUPERUSER NOCREATEDB NOCREATEROLE"
                ).format(
                    sql.Identifier(role),
                    sql.Literal(os.environ["SMARTREGRESSION_RUNTIME_DB_PASSWORD"]),
                )
            )
    with database_engine(settings) as engine:
        with engine.connect() as connection:
            config = Config("/app/alembic.ini")
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        with engine.begin() as connection:
            apply_web_runtime_grants(connection, role)
    root = Path("/app/var")
    for directory in [root, root / "web-reports", root / "web-ai", root / "web-repositories"]:
        directory.mkdir(exist_ok=True)
        os.chown(directory, 10001, 10001)
    print(json.dumps({"migrated": True, "runtime_ddl": False, "scope": "owned compose database"}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("Compose migration failed; private details withheld.") from None
