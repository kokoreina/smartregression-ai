"""Synthetic 150-file import chain; no network, source execution or provider call."""

import json
import platform
import time
import tracemalloc
from pathlib import Path

from smartregression.adapters.diagram_layout import ArchifyLayout
from smartregression.adapters.parsers.javascript import parse_javascript
from smartregression.contracts.diagrams import DiagramQuery
from smartregression.core.diagrams import dependency_document
from smartregression.core.explorer.graph import build_graph, impact


def main():
    sources = {
        f"part{index:03}.js": (
            (f'import {{value}} from "./part{index - 1:03}.js";\n' if index else "")
            + f"export const item{index} = {index};\n"
        )
        for index in range(150)
    }
    tracemalloc.start()
    started = time.perf_counter()
    graph = build_graph("synthetic-benchmark", "a" * 40, sources, parse_javascript)
    parse_seconds = time.perf_counter() - started
    result = impact(graph, {"part000.js"})
    assert result.direct == ["part001.js"] and len(result.indirect) == 148
    assert len([edge for edge in graph.edges if edge.kind == "imports"]) == 149
    query = DiagramQuery(mode="dependencies")
    diagram = dependency_document(graph, "https://github.com/example/benchmark", query)
    started = time.perf_counter()
    diagram = ArchifyLayout()(diagram, query)
    layout_seconds = time.perf_counter() - started
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    result = {
        "data_kind": "synthetic",
        "source_execution": False,
        "provider_calls": 0,
        "os": platform.system(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "files": len(sources),
        "source_bytes": sum(len(s.encode()) for s in sources.values()),
        "parser_seconds_with_tracemalloc": round(parse_seconds, 3),
        "layout_seconds": round(layout_seconds, 3),
        "canvas_nodes": len(diagram.nodes),
        "canvas_edges": len(diagram.edges),
        "total_nodes": diagram.total_nodes,
        "truncated": diagram.truncated,
        "python_traced_peak_bytes": peak,
        "memory_limitations": "Python traced allocations only; excludes Node/OS and browser.",
        "layout_engine": diagram.layout_engine,
    }
    output = Path("var/ux-upgrade")
    (output / "benchmark.json").write_text(json.dumps(result, indent=2), "utf-8")
    (output / "benchmark-diagram.json").write_text(diagram.model_dump_json(), "utf-8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
