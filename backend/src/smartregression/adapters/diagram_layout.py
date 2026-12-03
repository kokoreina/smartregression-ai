"""Bounded trusted Archify subprocess; receives diagram metadata, never repository code."""

import json
import math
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


def _compact_points(points: list[list[int]]) -> list[list[int]]:
    cleaned: list[list[int]] = []
    for pt in points:
        if not cleaned or cleaned[-1] != pt:
            cleaned.append(pt)
    return cleaned if len(cleaned) >= 2 else [points[0], points[-1]]


def _rebalance_horizontal_tree(
    document: DiagramDocument, boxes: dict[str, dict]
) -> tuple[dict[str, dict], dict[tuple[str, str], list[list[int]]]]:
    root = next((n for n in document.nodes if not n.parent), None)
    if root is None:
        return boxes, {}
    children_of: dict[str, list[str]] = {n.id: [] for n in document.nodes}
    for node in document.nodes:
        if node.parent and node.parent in children_of:
            children_of[node.parent].append(node.id)

    margin_x, margin_y = 32, 48
    depth_gap, col_gap, row_gap = 56, 36, 16
    max_leaf_rows, rail_pad, spine_pad = 6, 18, 14

    groups_of: dict[str, list[tuple[str, list[str]]]] = {}
    for nid, kids in children_of.items():
        groups: list[tuple[str, list[str]]] = []
        leaf_run: list[str] = []

        def flush_leaves(acc: list[str] = leaf_run, out: list[tuple[str, list[str]]] = groups):
            if not acc:
                return
            if len(acc) > max_leaf_rows:
                out.append(("grid", list(acc)))
            else:
                for item in acc:
                    out.append(("single", [item]))
            acc.clear()

        for kid in kids:
            if children_of[kid]:
                flush_leaves()
                groups.append(("branch", [kid]))
            else:
                leaf_run.append(kid)
        flush_leaves()
        groups_of[nid] = groups

    subtree_h: dict[str, int] = {}
    group_heights: dict[tuple[str, int], int] = {}

    def measure(nid: str) -> int:
        box_h = int(boxes[nid]["height"])
        groups = groups_of[nid]
        if not groups:
            subtree_h[nid] = box_h
            return box_h
        heights: list[int] = []
        for idx, (kind, members) in enumerate(groups):
            if kind == "grid":
                cols = math.ceil(len(members) / max_leaf_rows)
                rows = math.ceil(len(members) / cols)
                col_hs = []
                for col in range(cols):
                    chunk = members[col * rows : (col + 1) * rows]
                    col_hs.append(
                        sum(int(boxes[m]["height"]) for m in chunk)
                        + row_gap * max(0, len(chunk) - 1)
                    )
                gh = rail_pad + max(col_hs)
            else:
                gh = measure(members[0])
            group_heights[(nid, idx)] = gh
            heights.append(gh)
        total_kids_h = sum(heights) + row_gap * max(0, len(heights) - 1)
        subtree_h[nid] = max(box_h, total_kids_h)
        return subtree_h[nid]

    measure(root.id)
    placed: dict[str, dict] = {}
    grid_meta: dict[str, tuple[int, int]] = {}

    def place(nid: str, x_left: int, y_top: float) -> None:
        box_w, box_h = int(boxes[nid]["width"]), int(boxes[nid]["height"])
        groups = groups_of[nid]
        if not groups:
            placed[nid] = {
                **boxes[nid],
                "x": round(x_left),
                "y": round(y_top),
                "width": box_w,
                "height": box_h,
            }
            return
        child_x = x_left + box_w + depth_gap
        heights = [group_heights[(nid, idx)] for idx in range(len(groups))]
        total_kids_h = sum(heights) + row_gap * max(0, len(heights) - 1)
        cursor_y = y_top + (subtree_h[nid] - total_kids_h) / 2
        attach_ys: list[float] = []
        for idx, (kind, members) in enumerate(groups):
            gh = heights[idx]
            if kind == "grid":
                cols = math.ceil(len(members) / max_leaf_rows)
                rows = math.ceil(len(members) / cols)
                rail_y = round(cursor_y + 6)
                cards_top = cursor_y + rail_pad
                col_x = child_x + spine_pad
                for col in range(cols):
                    chunk = members[col * rows : (col + 1) * rows]
                    col_w = max(int(boxes[m]["width"]) for m in chunk)
                    spine_x = round(col_x - spine_pad)
                    item_y = cards_top
                    for m in chunk:
                        mh = int(boxes[m]["height"])
                        placed[m] = {
                            **boxes[m],
                            "x": round(col_x),
                            "y": round(item_y),
                            "width": col_w,
                            "height": mh,
                        }
                        grid_meta[m] = (rail_y, spine_x)
                        item_y += mh + row_gap
                    col_x += col_w + col_gap
                attach_ys.append(float(rail_y))
            else:
                cid = members[0]
                place(cid, child_x, cursor_y)
                attach_ys.append(placed[cid]["y"] + placed[cid]["height"] / 2)
            cursor_y += gh + row_gap
        mid_attach = (attach_ys[0] + attach_ys[-1]) / 2
        clamped_y = max(y_top, min(y_top + subtree_h[nid] - box_h, mid_attach - box_h / 2))
        placed[nid] = {
            **boxes[nid],
            "x": round(x_left),
            "y": round(clamped_y),
            "width": box_w,
            "height": box_h,
        }

    place(root.id, margin_x, margin_y)
    routes: dict[tuple[str, str], list[list[int]]] = {}
    for edge in document.edges:
        p, c = placed[edge.source], placed[edge.target]
        start = [round(p["x"] + p["width"]), round(p["y"] + p["height"] / 2)]
        end = [round(c["x"]), round(c["y"] + c["height"] / 2)]
        mid_x = round(p["x"] + p["width"] + depth_gap / 2)
        if edge.target in grid_meta:
            rail_y, spine_x = grid_meta[edge.target]
            pts = [
                start,
                [mid_x, start[1]],
                [mid_x, rail_y],
                [spine_x, rail_y],
                [spine_x, end[1]],
                end,
            ]
        elif abs(start[1] - end[1]) < 2:
            y = round((start[1] + end[1]) / 2)
            pts = [[start[0], y], [end[0], y]]
        else:
            pts = [start, [mid_x, start[1]], [mid_x, end[1]], end]
        routes[(edge.source, edge.target)] = _compact_points(pts)
    return placed, routes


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
    custom_routes: dict[tuple[str, str], list[list[int]]] = {}
    if (
        document.mode == "structure"
        and geometry.get("direction") == "right"
        and len(document.nodes) > 1
    ):
        boxes, custom_routes = _rebalance_horizontal_tree(document, boxes)
    # The pinned architecture report preserves input connection order but omits IDs.
    # Compare endpoints on every record; never merge parallel edges by endpoint pair.
    projected = []
    for original, edge in zip(document.edges, edges, strict=True):
        if edge.get("from") != original.source or edge.get("to") != original.target:
            raise ValueError("diagram_layout_identity")
        points = custom_routes.get((original.source, original.target), edge["points"])
        projected.append(
            original.model_dump() | {"points": points, "label_at": edge.get("labelAt")}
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
