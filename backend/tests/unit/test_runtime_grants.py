"""Unit tests ensuring runtime grants and expected schema revision stay in sync with Alembic."""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory

from smartregression.adapters.storage.runtime_grants import (
    ALL_WEB_RUNTIME_TABLES,
    EXPECTED_SCHEMA_REVISION,
    WEB_APPEND_ONLY_TABLES,
    WEB_CRUD_TABLES,
    WEB_EPHEMERAL_TABLES,
    WEB_MUTABLE_TABLES,
    WEB_READ_ONLY_TABLES,
    apply_web_runtime_grants,
    check_runtime_schema_ready,
)
from smartregression.adapters.storage.schema import metadata

CLI_ONLY_TABLES = frozenset({"index_chunks", "knowledge_indexes", "test_cases", "test_inventories"})


def test_expected_schema_revision_matches_alembic_head():
    root = Path(__file__).resolve().parents[3]
    cfg = Config(str(root / "alembic.ini"))
    head = ScriptDirectory.from_config(cfg).get_current_head()
    assert EXPECTED_SCHEMA_REVISION == head


def test_all_web_schema_tables_have_unique_runtime_grant_tier():
    tiers = [
        set(WEB_READ_ONLY_TABLES),
        set(WEB_APPEND_ONLY_TABLES),
        set(WEB_MUTABLE_TABLES),
        set(WEB_EPHEMERAL_TABLES),
        set(WEB_CRUD_TABLES),
    ]
    # No table should accidentally appear in two different privilege tiers.
    seen: set[str] = set()
    for tier in tiers:
        assert not (seen & tier)
        seen |= tier

    schema_tables = {table.name for table in metadata.tables.values()} - CLI_ONLY_TABLES
    assert ALL_WEB_RUNTIME_TABLES == schema_tables


def test_apply_web_runtime_grants_enforces_least_privilege_and_validates_role():
    executed: list[str] = []

    class FakeConn:
        def execute(self, statement):
            executed.append(str(statement))

    apply_web_runtime_grants(FakeConn(), "smartregression_web_runtime")
    joined = "\n".join(executed)
    assert "GRANT USAGE ON SCHEMA smartregression TO smartregression_web_runtime" in joined
    assert (
        "REVOKE ALL ON smartregression.alembic_version FROM smartregression_web_runtime" in joined
    )
    assert "smartregression.web_commit_notifications" in joined
    assert "CREATE " not in joined and "ALTER " not in joined and "DROP " not in joined

    for bad in ("", "bad role", "role; DROP TABLE x;--", "UPPERCASE"):
        with pytest.raises(ValueError, match="invalid_runtime_role"):
            apply_web_runtime_grants(FakeConn(), bad)


def test_check_runtime_schema_ready_warns_without_raising(caplog):
    class FakeResult:
        def __init__(self, value):
            self._value = value

        def scalar_one(self):
            return self._value

    class FakeConn:
        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

        def execute(self, stmt, params=None):
            name = (params or {}).get("name", "")
            if "web_commit_notifications" in name:
                return FakeResult(False)
            return FakeResult(True)

    class FakeEngine:
        def connect(self):
            return FakeConn()

    with caplog.at_level("WARNING"):
        missing = check_runtime_schema_ready(FakeEngine())
    assert missing == ["web_commit_notifications"]
    assert "migrate_local.py" in caplog.text
