"""Active-active multi-EC2 startup coordination via shared PostgreSQL advisory locks."""

from contextlib import ExitStack, nullcontext
from types import SimpleNamespace

from smartregression import auth_config, composition
from smartregression.adapters.storage import config as storage_config
from smartregression.adapters.storage import connection as storage_connection
from smartregression.adapters.storage import web_run_store
from smartregression.application import web_runs


class _FakeLeaseConnection:
    def __init__(self, *, try_lock_result: bool):
        self.try_lock_result = try_lock_result
        self.statements: list[str] = []
        self.commits = 0

    def scalar(self, stmt):
        sql = str(stmt)
        self.statements.append(sql)
        if "pg_try_advisory_lock(741032)" in sql:
            return self.try_lock_result
        raise AssertionError(f"Unexpected scalar query: {sql}")

    def execute(self, stmt):
        self.statements.append(str(stmt))

    def commit(self):
        self.commits += 1


class _FakeEngine:
    def __init__(self, lease: _FakeLeaseConnection):
        self.lease = lease

    def connect(self):
        return nullcontext(self.lease)


def _patch_lease(monkeypatch, *, try_lock_result: bool):
    lease = _FakeLeaseConnection(try_lock_result=try_lock_result)
    monkeypatch.setattr(auth_config, "web_environment", lambda: {})
    monkeypatch.setattr(storage_config, "load_database_settings", lambda *_a, **_kw: "settings")
    monkeypatch.setattr(
        storage_connection,
        "database_engine",
        lambda *_a, **_kw: nullcontext(_FakeEngine(lease)),
    )
    return lease


def test_cluster_lease_cold_start_recovers_then_downgrades_to_shared(monkeypatch):
    lease = _patch_lease(monkeypatch, try_lock_result=True)
    with ExitStack() as stack:
        cold_start, finish_startup = composition.acquire_product_cluster_lease(stack)
        assert cold_start is True
        assert lease.statements == ["SELECT pg_try_advisory_lock(741032)"]
        assert lease.commits == 1

        finish_startup()
        assert lease.statements == [
            "SELECT pg_try_advisory_lock(741032)",
            "SELECT pg_advisory_lock_shared(741032)",
            "SELECT pg_advisory_unlock(741032)",
        ]
        assert lease.commits == 2


def test_cluster_lease_peer_node_joins_without_error_and_skips_interrupt(monkeypatch):
    lease = _patch_lease(monkeypatch, try_lock_result=False)
    interrupted = []

    class _FakeRunStore:
        def __init__(self, engine):
            self.engine = engine

        def interrupt(self):
            interrupted.append("called")

    monkeypatch.setattr(web_run_store, "PostgresWebRunStore", _FakeRunStore)
    monkeypatch.setattr(web_runs, "WebRunService", lambda store, analyze: (store, analyze))
    monkeypatch.setattr(
        composition, "published_repository_service", lambda _auth: SimpleNamespace(analyze="fn")
    )

    auth = SimpleNamespace(store=SimpleNamespace(engine="pg-engine"))
    with ExitStack() as stack:
        service = composition.durable_run_service(stack, auth)

    assert service[1] == "fn"
    assert interrupted == []
    assert lease.statements == [
        "SELECT pg_try_advisory_lock(741032)",
        "SELECT pg_advisory_lock_shared(741032)",
    ]
    assert lease.commits == 1
