"""Metadata endpoints cannot bypass project ownership, verified sessions or CSRF."""

from types import SimpleNamespace

from fastapi.testclient import TestClient

from smartregression.api.main import create_app
from smartregression.api.project_dependencies import product_csrf, verified_owner
from smartregression.application.auth import AuthFailure
from smartregression.auth_config import AuthSettings
from smartregression.contracts.repository_sync import RepositorySyncStatus

PATH = "/api/v1/projects/11111111-1111-4111-8111-111111111111/repository-sync"


def client(*, foreign=False, csrf=True):
    calls = []

    def get(*_):
        if foreign:
            raise AuthFailure("project_not_found", 404)
        return SimpleNamespace(id="project", archived=False)

    sync = SimpleNamespace(status=lambda *_: calls.append("read") or RepositorySyncStatus())
    sync.request = lambda *_: (
        {"id": "22222222-2222-4222-8222-222222222222", "status": "queued"},
        True,
    )
    sync.process_once = lambda *_: calls.append("check")
    app = create_app(
        mode="product",
        project_service=SimpleNamespace(get=get, repository_sync=sync),
        auth_settings=AuthSettings("http://127.0.0.1:5173", b"x" * 32, True),
    )
    app.dependency_overrides[verified_owner] = lambda: SimpleNamespace(id="owner")
    if csrf:
        app.dependency_overrides[product_csrf] = lambda: None
    return TestClient(app), calls


def test_get_reads_cache_without_scheduling_work():
    c, calls = client()
    assert c.get(PATH).status_code == 200
    assert calls == ["read"]


def test_explicit_check_is_accepted_and_scheduled_once():
    c, calls = client()
    assert c.post(PATH + "/check", json={}).status_code == 202
    assert calls == ["read", "check"]


def test_foreign_parent_is_rejected_before_shared_cache():
    c, calls = client(foreign=True)
    assert c.get(PATH).status_code == 404
    assert c.post(PATH + "/check", json={}).status_code == 404
    assert calls == []


def test_csrf_is_required_for_manual_metadata_check():
    c, calls = client(csrf=False)
    response = c.post(PATH + "/check", json={}, headers={"Origin": "http://127.0.0.1:5173"})
    assert response.status_code == 403 and response.json()["code"] == "csrf_invalid"
    assert not calls
