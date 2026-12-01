"""Generate explicitly synthetic browser fixtures using the real diagram projector/layout."""

import json
from pathlib import Path

from smartregression.adapters.diagram_layout import ArchifyLayout
from smartregression.adapters.parsers.javascript import parse_javascript
from smartregression.contracts.diagrams import DiagramQuery
from smartregression.contracts.repository import RepositoryTree
from smartregression.core.diagrams import dependency_document, structure_document
from smartregression.core.explorer.graph import build_graph

ROOT = Path(__file__).resolve().parents[2]
SHA = "a" * 40


def main():
    sources = {
        "app/main.js": 'import {pay} from "../billing/pay.js"; export function main(){pay()}',
        "billing/pay.js": 'import {save} from "../storage/db.js"; export function pay(){save()}',
        "storage/db.js": "export function save(){}",
        "tests/main.js": 'import "../app/main.js";',
    }
    entries = [
        {"path": path, "kind": "directory"} for path in ["app", "billing", "storage", "tests"]
    ]
    entries += [
        {"path": path, "kind": "file", "size": len(content)} for path, content in sources.items()
    ]
    tree = RepositoryTree(
        repository_url="https://github.com/example/diagram-demo",
        commit=SHA,
        tree_sha="b" * 40,
        entries=entries,
    )
    graph = build_graph("demo", SHA, sources, parse_javascript)
    docs = {}
    for mode in ["structure", "architecture", "dependencies"]:
        for expanded in [False, True] if mode == "structure" else [False]:
            query = DiagramQuery(mode=mode, expanded=["app"] if expanded else [])
            doc = (
                structure_document(tree, query)
                if mode == "structure"
                else dependency_document(graph, tree.repository_url, query)
            )
            docs[mode + ("-expanded" if expanded else "")] = ArchifyLayout()(doc, query).model_dump(
                mode="json"
            )
    output = ROOT / "frontend/tests/fixtures/diagrams.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps({"synthetic": True, "documents": docs}, ensure_ascii=False, indent=2), "utf-8"
    )
    print("Generated synthetic fixtures with real Archify layout.")


if __name__ == "__main__":
    main()
