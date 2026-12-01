"""One public GitHub smoke through actual acquisition/parser/layout; no provider calls."""

import json
import platform
import time
from contextlib import contextmanager
from pathlib import Path
from subprocess import TimeoutExpired
from types import SimpleNamespace

import httpx

from smartregression.adapters.diagram_layout import ArchifyLayout
from smartregression.adapters.github_repository import GithubRepository
from smartregression.adapters.parsers.javascript import parse_javascript
from smartregression.application.explorer import ExplorerService
from smartregression.contracts.diagrams import DiagramQuery
from smartregression.core.diagrams import dependency_document, structure_document

ROOT = Path(__file__).resolve().parents[2]
URL = "https://github.com/andialbrecht/sqlparse"
SHA = "be3b7a68d07af5a22b49765e26d2541be640999f"


class Store:
    snapshot = None

    def project(self, *_):
        return SimpleNamespace(repository_url=URL, archived=False)

    def load(self, *_):
        return None

    def save(self, owner, project, snapshot, sources):
        self.snapshot = snapshot


def main():
    output = ROOT / "var/diagrams-live"
    output.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def factory(url):
        with httpx.Client() as client:
            yield GithubRepository(url, output, client)

    result = {
        "repository_url": URL,
        "commit": SHA,
        "provider_calls": 0,
        "os": platform.system(),
        "machine": platform.machine(),
        "python": platform.python_version(),
    }
    started = time.perf_counter()
    try:
        snapshot = ExplorerService(Store(), factory, parse_javascript).materialize(
            "live-smoke", "live-smoke", SHA
        )
        result["acquisition_and_parser_seconds"] = round(time.perf_counter() - started, 3)
        result["tree_entries"] = len(snapshot.tree.entries)
        result["analyzed_files"] = len(snapshot.graph.coverage.analyzed_files)
        result["modes"] = {}
        for mode in ("structure", "architecture", "dependencies"):
            query = DiagramQuery(
                mode=mode,
                scope="sqlparse" if mode == "dependencies" else "",
                focus="sqlparse/lexer.py" if mode == "dependencies" else "",
                depth=1,
            )
            doc = (
                structure_document(snapshot.tree, query)
                if mode == "structure"
                else dependency_document(snapshot.graph, URL, query)
            )
            started = time.perf_counter()
            doc = ArchifyLayout()(doc, query)
            result["modes"][mode] = {
                "nodes": len(doc.nodes),
                "edges": len(doc.edges),
                "layout_seconds": round(time.perf_counter() - started, 3),
                "layout_engine": doc.layout_engine,
                "view_query": query.model_dump(),
            }
            (output / f"{mode}.json").write_text(doc.model_dump_json(indent=2), "utf-8")
        result["passed"] = True
    except (ValueError, OSError, TimeoutError, TimeoutExpired) as error:
        result["passed"] = False
        result["error_type"] = type(error).__name__
    (output / "result.json").write_text(json.dumps(result, indent=2), "utf-8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
