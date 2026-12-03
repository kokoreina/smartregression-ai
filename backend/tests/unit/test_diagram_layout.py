"""Real trusted renderer smoke and adversarial geometry, with no external calls."""

import pytest
from backend.tests.unit.test_diagrams import SHA, tree

from smartregression.adapters.diagram_layout import ArchifyLayout, apply_geometry
from smartregression.adapters.parsers.javascript import parse_javascript
from smartregression.contracts.diagrams import DiagramQuery
from smartregression.core.diagrams import dependency_document, structure_document
from smartregression.core.explorer.graph import build_graph


@pytest.mark.parametrize("mode", ["structure", "architecture", "dependencies"])
def test_real_archify_preserves_topology_and_produces_non_overlapping_boxes(mode):
    query = DiagramQuery(mode=mode)
    doc = (
        structure_document(tree(), query)
        if mode == "structure"
        else dependency_document(
            build_graph(
                "repo",
                SHA,
                {"app/main.js": 'import "../lib/core.js";', "lib/core.js": ""},
                parse_javascript,
            ),
            tree().repository_url,
            query,
        )
    )
    result = ArchifyLayout()(doc, query)
    assert result.layout_engine == "archify"
    assert {n.id for n in result.nodes} == {n.id for n in doc.nodes}
    assert all(len(e.points) >= 2 for e in result.edges)
    for index, a in enumerate(result.nodes):
        for b in result.nodes[index + 1 :]:
            assert (
                a.x + a.width <= b.x
                or b.x + b.width <= a.x
                or a.y + a.height <= b.y
                or b.y + b.height <= a.y
            )


def test_geometry_cannot_drop_nodes_or_cross_snapshot_evidence():
    doc = structure_document(tree(), DiagramQuery())
    with pytest.raises(ValueError, match="identity"):
        apply_geometry(doc, {"ok": True, "nodes": [], "edges": []})


def test_horizontal_structure_tree_wraps_large_leaf_runs_and_centers_root_without_overlap():
    from smartregression.contracts.repository import RepositoryTree

    entries = [
        {"path": ".agents", "kind": "directory"},
        {"path": ".agents/skills", "kind": "directory"},
        *[{"path": f".agents/skills/skill-{i:02d}", "kind": "directory"} for i in range(12)],
        *[{"path": f"module_{i:02d}.py", "kind": "file", "size": 10} for i in range(20)],
    ]
    repo_tree = RepositoryTree(
        repository_url="https://github.com/example/repo",
        commit=SHA,
        tree_sha="b" * 40,
        entries=entries,
    )
    query = DiagramQuery(
        mode="structure", orientation="right", expanded=[".agents", ".agents/skills"]
    )
    doc = structure_document(repo_tree, query)
    result = ArchifyLayout()(doc, query)
    assert result.layout_engine == "archify"
    root = next(n for n in result.nodes if n.parent is None)
    others = [n for n in result.nodes if n.parent is not None]
    assert all(root.x + root.width < n.x for n in others)
    min_y = min(n.y for n in others)
    max_y = max(n.y + n.height for n in others)
    assert min_y < root.y < max_y
    assert max_y - min_y < 1100
    for index, a in enumerate(result.nodes):
        for b in result.nodes[index + 1 :]:
            assert (
                a.x + a.width <= b.x
                or b.x + b.width <= a.x
                or a.y + a.height <= b.y
                or b.y + b.height <= a.y
            )
