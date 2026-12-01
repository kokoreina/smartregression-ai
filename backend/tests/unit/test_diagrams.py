"""Independent expectations for snapshot diagrams, not renderer implementation details."""

import pytest

from smartregression.adapters.parsers.javascript import parse_javascript
from smartregression.contracts.diagrams import DiagramQuery
from smartregression.contracts.repository import RepositoryTree
from smartregression.core.diagrams import dependency_document, structure_document
from smartregression.core.explorer.graph import build_graph

SHA = "a" * 40


def tree():
    return RepositoryTree(
        repository_url="https://github.com/example/demo",
        commit=SHA,
        tree_sha="b" * 40,
        entries=[
            {"path": "src", "kind": "directory"},
            {"path": "src/a.js", "kind": "file", "size": 10},
            {"path": "src/b.js", "kind": "file", "size": 10},
            {"path": "README.md", "kind": "file", "size": 10},
        ],
    )


def test_structure_is_complete_without_source_or_provider():
    doc = structure_document(tree(), DiagramQuery(mode="structure"))
    assert {n.path for n in doc.nodes} == {"", "src", "README.md"}
    assert next(n for n in doc.nodes if n.path == "src").member_count == 2
    assert all(e.kind == "contains" for e in doc.edges)
    assert doc.coverage is None and not doc.steps


def test_structure_search_reveals_ancestors_and_selected_file():
    doc = structure_document(tree(), DiagramQuery(mode="structure", search="b.js"))
    assert {n.path for n in doc.nodes} == {"", "src", "src/b.js"}


def test_structure_refuses_escape_and_does_not_silently_clip_expanded_tree():
    with pytest.raises(ValueError):
        DiagramQuery(mode="structure", scope="../etc")
    entries = [{"path": f"file{i}.js", "kind": "file", "size": 1} for i in range(160)]
    value = tree().model_dump() | {"entries": entries}
    with pytest.raises(ValueError, match="diagram_scope_limit"):
        structure_document(RepositoryTree.model_validate(value), DiagramQuery())


def test_module_aggregation_precedes_canvas_limit_and_preserves_edge_evidence():
    sources = {f"src/app{i}.js": 'import "../lib/core.js";' for i in range(160)}
    sources["lib/core.js"] = "export const x=1;"
    graph = build_graph("repo", SHA, sources, parse_javascript)
    doc = dependency_document(graph, tree().repository_url, DiagramQuery(mode="architecture"))
    assert {n.path for n in doc.nodes} == {"src", "lib"}
    assert len(doc.edges) == 1 and doc.edges[0].weight == 160
    assert doc.edges[0].evidence and doc.edges[0].kind == "imports"
    assert doc.flow_kind == "module_dependencies"
    assert all(step.edge_ids for step in doc.steps)
    assert "runtime" in " ".join(doc.limitations).lower()


def test_dependency_direction_and_cycle_do_not_invent_a_runtime_flow():
    graph = build_graph(
        "repo", SHA, {"a.js": 'import "./b.js";', "b.js": 'import "./a.js";'}, parse_javascript
    )
    doc = dependency_document(graph, tree().repository_url, DiagramQuery(mode="dependencies"))
    by_id = {n.id: n.path for n in doc.nodes}
    assert {(by_id[e.source], by_id[e.target]) for e in doc.edges} == {
        ("a.js", "b.js"),
        ("b.js", "a.js"),
    }
    assert all(e.evidence[0].commit == SHA for e in doc.edges)


def test_dependency_focus_keeps_incoming_importers():
    graph = build_graph(
        "repo", SHA, {"a.js": 'import "./b.js";', "b.js": "", "isolated.js": ""}, parse_javascript
    )
    doc = dependency_document(
        graph,
        tree().repository_url,
        DiagramQuery(mode="dependencies", focus="b.js", direction="dependents", depth=1),
    )
    assert {n.path for n in doc.nodes} == {"a.js", "b.js"}


def test_explicit_unknown_focus_is_rejected():
    graph = build_graph("repo", SHA, {"a.js": ""}, parse_javascript)
    with pytest.raises(ValueError, match="unknown_focus_path"):
        dependency_document(
            graph, tree().repository_url, DiagramQuery(mode="dependencies", focus="missing.js")
        )


def test_call_diagram_keeps_distinct_symbols_and_their_source_ranges():
    graph = build_graph(
        "repo",
        SHA,
        {
            "a.js": 'import {pay} from "./b.js"; function first(){pay()} function second(){pay()}',
            "b.js": "export function pay(){}",
        },
        parse_javascript,
    )
    doc = dependency_document(
        graph, tree().repository_url, DiagramQuery(mode="dependencies", relation="calls")
    )
    assert {node.label for node in doc.nodes} == {"first", "second", "pay"}
    assert len(doc.edges) == 2
    assert all(node.evidence[0].kind == "source_range" for node in doc.nodes)
