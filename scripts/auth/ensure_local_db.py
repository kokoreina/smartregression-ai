"""Idempotent local DB bootstrap: auto-provisions fresh clones & auto-migrates after git pull.

Uses only the labelled local development container managed by prepare_local / start_owned.
Private credentials and DSNs are never printed.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.engine import make_url

from smartregression.adapters.storage.config import DatabaseSettings
from smartregression.adapters.storage.connection import database_engine
from smartregression.adapters.storage.runtime_grants import missing_runtime_tables
from smartregression.auth_config import web_environment

ROOT = Path(__file__).resolve().parents[2]


def _run_script(relative_path: str, *, env: dict[str, str]) -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / relative_path)],
        cwd=str(ROOT),
        env=env,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"step_failed:{relative_path}")


def main() -> int:
    directory = ROOT / "var/auth"
    if any(p.is_symlink() or p.is_junction() for p in (directory, *directory.parents)):
        raise ValueError("unsafe_workspace")

    env_file = directory / "web.env"
    context_file = directory / "local-context.json"
    child_env = dict(os.environ)
    child_env["PYTHONPATH"] = str(ROOT / "backend/src")

    if not context_file.exists():
        print("Chua co DB local -> dang khoi tao DB Docker, chay migration & cap quyen runtime...")
        _run_script("scripts/auth/prepare_local.py", env=child_env)
        print("Da khoi tao xong DB local o phien ban moi nhat.")
        return 0

    _run_script("scripts/auth/start_owned.py", env=child_env)

    child_env["SMARTREGRESSION_WEB_ENV_FILE"] = str(env_file)
    os.environ["SMARTREGRESSION_WEB_ENV_FILE"] = str(env_file)
    web_env = web_environment()
    url = make_url(web_env["SMARTREGRESSION_MIGRATION_DATABASE_URL"])
    if url.host != "127.0.0.1" or url.database != "smartregression_auth_local":
        raise ValueError("owned_database_required")

    cfg = Config(str(ROOT / "alembic.ini"))
    head_rev = ScriptDirectory.from_config(cfg).get_current_head()

    with database_engine(DatabaseSettings(url, allow_loopback_test=True)) as engine:
        with engine.connect() as conn:
            current_rev = conn.execute(
                text("SELECT version_num FROM smartregression.alembic_version")
            ).scalar_one_or_none()
            missing = missing_runtime_tables(conn, role="smartregression_web_runtime")

    if current_rev != head_rev or missing:
        print(
            f"DB local can dong bo (current={current_rev}, head={head_rev}, "
            f"missing_grants={len(missing)}) -> dang tu dong backup & chay migrate_local.py..."
        )
        _run_script("scripts/auth/migrate_local.py", env=child_env)
        return 0

    print(f"DB local da o phien ban moi nhat ({current_rev}) va du quyen runtime.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        code = str(error) if str(error).startswith("step_failed:") else type(error).__name__
        print(
            f"Khong the tu dong chuan bi DB local ({code}). "
            "Hay dam bao Docker Desktop dang chay roi thu lai.",
            file=sys.stderr,
        )
        sys.exit(1)
