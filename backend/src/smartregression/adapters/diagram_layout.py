"""Bounded trusted Archify subprocess; receives diagram metadata, never repository code."""

import json
import os
import shutil
import tempfile
from pathlib import Path
from threading import BoundedSemaphore

from smartregression.adapters.bounded_process import bounded_command
from smartregression.contracts.diagrams import DiagramDocument, DiagramQuery

RUNTIME = Path(__file__).resolve().parents[1] / "vendor/archify/archify"
ROOT = Path(__file__).resolve().parents[4]
SLOTS = BoundedSemaphore(2)


def short_label(label: str) -> str:
    return label if len(label) <= 32 else label[:29] + "…"


def archify_input(document: DiagramDocument, query: DiagramQuery) -> dict:
    tree = document.mode == "structure"
    value = {
        "schema_version": 1,
        "diagram_type": "tree" if tree else "architecture",
        "meta": {
            "title": document.title,
            "output": "diagram.html",
            "quality_profile": "showcase" if document.flow_kind == "architecture" else "standard",
            "animation": "none",
        },
    }
    if tree:
        value["layout"] = {"direction": query.orientation, "nodeW": 190, "nodeMaxW": 240}
        value["nodes"] = [
            {
                "id": n.id,
                "label": short_label(n.label),
                **({"parent": n.parent} if n.parent else {}),
                "sublabel": f"{n.member_count} files" if n.kind != "file" else "File",
            }
            for n in document.nodes
        ]
    else:
        value["layout"] = {"mode": "auto"}
        value["components"] = [
            {
                "id": n.id,
                "label": short_label(n.label),
                "type": (
                    {
                        "user": "external",
                        "frontend": "frontend",
                        "data": "database",
                        "external": "external",
                        "documentation": "external",
                        "catalog": "backend",
                        "tool": "backend",
                        "library": "backend",
                        "workflow": "backend",
                    }.get(n.component_type, "backend")
                ),
                "sublabel": short_label(n.role or "")
                if n.kind == "component"
                else f"{n.member_count} files"
                if n.kind == "module"
                else "Source file",
            }
            for n in document.nodes
        ]
        value["connections"] = [
            {
                "id": e.id,
                "from": e.source,
                "to": e.target,
                "label": e.label or f"{e.kind} ({e.weight})",
                "variant": "default",
            }
            for e in document.edges
        ]
    return value


def apply_geometry(document: DiagramDocument, geometry: dict) -> DiagramDocument:
    if geometry.get("ok") is not True:
        raise ValueError("diagram_layout_rejected")
    nodes = geometry.get("nodes", geometry.get("components", []))
    if {n.get("id") for n in nodes} != {n.id for n in document.nodes} or len(nodes) != len(
        document.nodes
    ):
        raise ValueError("diagram_layout_identity")
    boxes = {n["id"]: n for n in nodes}
    edges = geometry.get("edges", geometry.get("connections", []))
    if len(edges) != len(document.edges):
        raise ValueError("diagram_layout_identity")
    # The pinned architecture report preserves input connection order but omits IDs.
    # Compare endpoints on every record; never merge parallel edges by endpoint pair.
    projected = []
    for original, edge in zip(document.edges, edges, strict=True):
        if edge.get("from") != original.source or edge.get("to") != original.target:
            raise ValueError("diagram_layout_identity")
        projected.append(
            original.model_dump() | {"points": edge["points"], "label_at": edge.get("labelAt")}
        )
    payload = document.model_dump() | {
        "layout_engine": "archify",
        "edges": projected,
        "nodes": [
            n.model_dump() | {k: boxes[n.id][k] for k in ("x", "y", "width", "height")}
            for n in document.nodes
        ],
    }
    return DiagramDocument.model_validate(payload)


class ArchifyLayout:
    def __call__(self, document: DiagramDocument, query: DiagramQuery) -> DiagramDocument:
        if not document.nodes:
            return document.model_copy(update={"layout_engine": "archify"})
        node = shutil.which("node")
        if not node:
            raise ValueError("diagram_runtime_unavailable")
        if not SLOTS.acquire(blocking=False):
            raise ValueError("diagram_layout_busy")
        try:
            workspace = ROOT / "var/diagram-layout"
            if any(p.is_symlink() or p.is_junction() for p in (workspace, *workspace.parents)):
                raise ValueError("unsafe_workspace")
            workspace.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="render-", dir=workspace) as directory:
                candidate = Path(directory) / "candidate.json"
                candidate.write_text(
                    json.dumps(archify_input(document, query), ensure_ascii=False), "utf-8"
                )
                kind = "tree" if document.mode == "structure" else "architecture"
                renderer = RUNTIME / f"renderers/{kind}/render-{kind}.mjs"
                env = {
                    k: v
                    for k, v in os.environ.items()
                    if k.upper() in {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP"}
                }
                raw = bounded_command(
                    [
                        node,
                        "--max-old-space-size=256",
                        str(renderer),
                        str(candidate),
                        str(Path(directory) / "unused.html"),
                        "--layout-json",
                    ],
                    timeout=20,
                    cap=2_000_000,
                    env=env,
                )
                return apply_geometry(document, json.loads(raw))
        finally:
            SLOTS.release()
