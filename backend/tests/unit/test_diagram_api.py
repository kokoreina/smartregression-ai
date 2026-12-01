"""API contract and owner dependency gates without external services."""

from types import SimpleNamespace

from backend.tests.unit.test_diagram_service import NoSnapshot, Projects
from backend.tests.unit.test_diagrams import SHA
from fastapi.testclient import TestClient

from smartregression.api.main import create_app
from smartregression.api.project_dependencies import product_csrf, verified_owner
from smartregression.application.diagrams import DiagramService


def client():
    service = DiagramService(Projects(), NoSnapshot(), lambda d, q: d)
    app = create_app(mode="product", diagram_service=service)
    app.dependency_overrides[verified_owner] = lambda: SimpleNamespace(id="owner")
    app.dependency_overrides[product_csrf] = lambda: None
    return TestClient(app)


def test_structure_contract_and_snapshot_failure_are_separate():
    path = f"/api/v1/projects/11111111-1111-4111-8111-111111111111/diagrams/{SHA}"
    response = client().post(path, json={"mode": "structure"})
    assert response.status_code == 200
    assert response.json()["commit"] == SHA
    assert len(response.json()["nodes"]) == 3
    assert client().post(path, json={"mode": "architecture"}).status_code == 409
    assert client().post(path, json={"mode": "structure", "scope": "../etc"}).status_code == 422


def test_diagram_routes_do_not_bypass_authentication_or_mount_legacy_posts():
    path = f"/api/v1/projects/11111111-1111-4111-8111-111111111111/diagrams/{SHA}"
    app = create_app(mode="product")
    response = TestClient(app).post(path, json={"mode": "structure"})
    assert response.status_code in {401, 403, 503}
    assert TestClient(app).post("/repository-analyses", json={}).status_code == 404
