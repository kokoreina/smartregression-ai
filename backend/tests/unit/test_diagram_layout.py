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
