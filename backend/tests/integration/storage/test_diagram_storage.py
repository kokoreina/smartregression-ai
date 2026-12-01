"""Real PostgreSQL ownership, immutable diagrams, state conflict and concurrency."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from backend.tests.integration.storage.test_projects import projects  # noqa: F401 -- shared fixture
from backend.tests.unit.test_diagrams import SHA, tree

from smartregression.adapters.storage.diagram_store import PostgresDiagramStore
from smartregression.application.auth import AuthFailure
from smartregression.contracts.diagrams import DiagramQuery, DiagramStateInput
from smartregression.contracts.projects import ProjectCreate
from smartregression.core.diagrams import structure_document


@pytest.fixture
def diagram_store_fixture(request):
    service, user, stranger, owner = request.getfixturevalue("projects")
    project = service.create(
        user, ProjectCreate(title="Diagram fixture", repository_url=tree().repository_url)
    )
    return PostgresDiagramStore(service.store.engine), user, stranger, str(project.id), owner


def test_diagram_roundtrip_digest_and_owner_isolation(diagram_store_fixture):
    store, user, stranger, project, _ = diagram_store_fixture
    document = structure_document(tree(), DiagramQuery())
    store.save(user, project, "c" * 64, document)
    store.save(user, project, "c" * 64, document)
    assert store.load(user, project, "c" * 64) == document
    store.save_tree(user, project, "d" * 64, tree())
    assert store.load_tree(user, project, "d" * 64) == tree()
    with pytest.raises(AuthFailure, match="diagram_cache_conflict"):
        store.save(user, project, "c" * 64, document.model_copy(update={"title": "conflict"}))
    with pytest.raises(AuthFailure) as error:
        store.load(stranger, project, "c" * 64)
    assert error.value.status == 404


def test_diagram_state_scoped_by_commit_and_mode_with_version_conflict(diagram_store_fixture):
    store, user, _, project, _ = diagram_store_fixture
    body = DiagramStateInput(query=DiagramQuery(), selected="src/a.js")
    first = store.save_state(user, project, SHA, body)
    assert first.version == 1
    assert store.state(user, project, SHA, "structure") == first
    assert store.state(user, project, "b" * 40, "structure") is None
    assert store.state(user, project, SHA, "architecture") is None
    with pytest.raises(AuthFailure) as error:
        store.save_state(user, project, SHA, body)
    assert error.value.status == 409


def test_two_first_writers_only_one_state_update_wins(diagram_store_fixture):
    store, user, _, project, _ = diagram_store_fixture
    body = DiagramStateInput(query=DiagramQuery())

    def write(_):
        try:
            return store.save_state(user, project, SHA, body).version
        except AuthFailure as error:
            return error.status

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(write, range(2))) == [1, 409]
