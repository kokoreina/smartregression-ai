"""Unit tests for microservice-only repository gate."""

from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from smartregression.application.auth import AuthFailure
from smartregression.application.projects import ProjectService
from smartregression.contracts.projects import ProjectCreate
from smartregression.core.microservice_gate import is_microservice_repository


def test_accepts_microservice_repositories():
    assert is_microservice_repository(
        [
            "services/auth/package.json",
            "services/orders/package.json",
            "README.md",
        ]
    )
    assert is_microservice_repository(["deploy/local/compose.yaml", "backend/app.py"])
    assert is_microservice_repository(["api/Dockerfile", "worker/Dockerfile", "README.md"])
    assert is_microservice_repository(["k8s/deployment.yaml", "src/main.py"])
    assert is_microservice_repository(
        ["auth-service/pyproject.toml", "payment-service/pyproject.toml"]
    )


def test_rejects_non_microservice_repositories():
    assert not is_microservice_repository(["README.md", "docs/notes.md"])
    assert not is_microservice_repository(["pyproject.toml", "src/lib/core.py", "tests/test_a.py"])
    assert not is_microservice_repository(["package.json", "src/index.js", "Dockerfile"])


def test_project_service_create_enforces_microservice_gate():
    class _Tx:
        def lock_owner(self, _owner):
            pass

        def active_count(self, _owner):
            return 0

        def create(self, owner, identity, body):
            return SimpleNamespace(id=identity, owner_id=owner, title=body.title)

        def activity(self, *_args):
            pass

    class _Store:
        @contextmanager
        def transaction(self):
            yield _Tx()

    overview = SimpleNamespace(commits=[SimpleNamespace(sha="a" * 40)])

    monolith_service = ProjectService(
        _Store(),
        inspect=lambda _url: overview,
        tree=lambda _req: SimpleNamespace(
            entries=[SimpleNamespace(path="README.md"), SimpleNamespace(path="src/app.py")]
        ),
    )
    with pytest.raises(AuthFailure) as exc:
        monolith_service.create(
            "owner-1",
            ProjectCreate(
                title="Plain App",
                repository_url="https://github.com/owner/plain-app",
                description="",
            ),
        )
    assert exc.value.code == "microservice_architecture_required"
    assert exc.value.status == 422

    ms_service = ProjectService(
        _Store(),
        inspect=lambda _url: overview,
        tree=lambda _req: SimpleNamespace(
            entries=[
                SimpleNamespace(path="services/auth/pyproject.toml"),
                SimpleNamespace(path="services/orders/pyproject.toml"),
            ]
        ),
    )
    created = ms_service.create(
        "owner-1",
        ProjectCreate(
            title="Shop Microservices",
            repository_url="https://github.com/owner/shop-ms",
            description="",
        ),
    )
    assert created.title == "Shop Microservices"
