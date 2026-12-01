"""Authorization and failure separation at the diagram application boundary."""

from types import SimpleNamespace

import pytest
from backend.tests.unit.test_diagrams import SHA, tree

from smartregression.application.auth import AuthFailure
from smartregression.application.diagrams import DiagramService
from smartregression.contracts.diagrams import DiagramQuery


class Projects:
    def get(self, owner, project):
        if owner != "owner":
            raise AuthFailure("project_not_found", 404)
        return SimpleNamespace(repository_url=tree().repository_url)

    def tree(self, owner, project, commit):
        self.get(owner, project)
        return tree()


class NoSnapshot:
    def read(self, *_):
        raise AuthFailure("snapshot_not_ready", 409)


def test_structure_succeeds_when_snapshot_cannot_be_acquired():
    service = DiagramService(Projects(), NoSnapshot(), lambda d, q: d)
    assert service.build("owner", "project", SHA, DiagramQuery()).mode == "structure"
    with pytest.raises(AuthFailure) as error:
        service.build("owner", "project", SHA, DiagramQuery(mode="architecture"))
    assert error.value.status == 409


def test_owner_is_checked_before_cache_or_layout():
    def forbidden(*_):
        pytest.fail("unauthorized caller reached layout")

    service = DiagramService(Projects(), NoSnapshot(), forbidden)
    with pytest.raises(AuthFailure) as error:
        service.build("stranger", "project", SHA, DiagramQuery())
    assert error.value.status == 404


def test_layout_failure_preserves_topology_and_is_explicit():
    def broken(*_):
        raise ValueError("renderer_rejected")

    result = DiagramService(Projects(), NoSnapshot(), broken).build(
        "owner", "project", SHA, DiagramQuery()
    )
    assert result.layout_engine == "simple" and len(result.nodes) == 3
    assert any("Archify" in reason for reason in result.limitations)


def test_expanding_a_new_branch_reuses_pinned_tree_without_network():
    class CountingProjects(Projects):
        calls = 0

        def tree(self, *args):
            self.calls += 1
            return super().tree(*args)

    class Cache:
        tree = None

        def load(self, *_):
            return None

        def load_tree(self, *_):
            return self.tree

        def save_tree(self, *args):
            self.tree = args[-1]

    projects = CountingProjects()
    service = DiagramService(projects, NoSnapshot(), lambda d, q: d, Cache())
    service.build("owner", "project", SHA, DiagramQuery())
    service.build("owner", "project", SHA, DiagramQuery(expanded=["src"]))
    assert projects.calls == 1
