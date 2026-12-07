"""Pinned native Archify HTML/SVG, with isolated host messages and semantic groups."""

import base64
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore

from smartregression.adapters.architecture_locale import localize_controls
from smartregression.adapters.bounded_process import CommandFailure, bounded_command
from smartregression.adapters.diagram_layout import RUNTIME

PALETTE = {
    "frontend": "#06b6d4",
    "backend": "#10b981",
    "database": "#a78bfa",
    "security": "#fb7185",
    "external": "#94a3b8",
    "infrastructure": "#eab308",
    "worker": "#34d399",
    "messaging": "#fb923c",
    "library": "#60a5fa",
    "tooling": "#c084fc",
    "mobile": "#06b6d4",
    "cli": "#60a5fa",
    "pipeline": "#34d399",
    "documentation": "#94a3b8",
    "other": "#94a3b8",
}
_RENDER_SLOTS = BoundedSemaphore(2)
MAX_OVERVIEW_CONNECTIONS = 30
MAX_EDGE_LABEL_LENGTH = 24
_EDGE_PRIORITY = {
    "request": 0,
    "authorization": 1,
    "storage": 2,
    "message": 3,
    "integration": 4,
    "configuration": 5,
    "deployment": 6,
}


_GENERIC_DOCKER_DUPLICATE_NAMES = frozenset(
    {"frontend", "web", "ui", "client", "backend", "api", "server", "app"}
)


def _collapse_to_c4_containers(nodes, links):
    """Collapse internal Logical modules/services and generic duplicate Docker entries.

    Preserves real microservices and databases/queues (e.g. mongodb, mysql, redis,
    rabbitmq, shipping, dispatch) as distinct containers while folding internal
    source modules or generic `frontend`/`backend` compose duplicates into their
    parent runtime container on the Overview diagram.
    """
    sub_techs = {"Logical module", "Logical service"}
    real_containers = [
        n for n in nodes if n.technology not in sub_techs and n.technology != "Docker service"
    ]
    if len(real_containers) < 2:
        return nodes, links, {}

    real_cats = {n.category for n in real_containers}

    def is_docker_dup(node) -> bool:
        if node.technology != "Docker service" or node.category not in real_cats:
            return False
        name = node.label.strip().lower()
        return name in _GENERIC_DOCKER_DUPLICATE_NAMES

    docker_dups = [n for n in nodes if is_docker_dup(n)]
    sub_nodes = [n for n in nodes if n.technology in sub_techs]
    if not sub_nodes and not docker_dups:
        return nodes, links, {}

    kept = [n for n in nodes if n.technology not in sub_techs and not is_docker_dup(n)]
    kept_ids = {n.id for n in kept}
    by_cat: dict[str, list] = {}
    for c in kept:
        by_cat.setdefault(c.category, []).append(c)

    # Map each folded node to its parent container.
    parent_of: dict[str, str] = {}
    child_counts: dict[str, int] = {}

    def find_parent(node):
        label_low = node.label.lower()
        if label_low.startswith("frontend") and "frontend" in by_cat:
            return by_cat["frontend"][0].id
        if node.category in by_cat:
            return by_cat[node.category][0].id
        # Try direct neighbor that is a kept container.
        for edge in links:
            if edge.source == node.id and edge.target in kept_ids:
                return edge.target
            if edge.target == node.id and edge.source in kept_ids:
                return edge.source
        return by_cat.get("backend", kept)[0].id

    for sub in sub_nodes:
        pid = find_parent(sub)
        parent_of[sub.id] = pid
        child_counts[pid] = child_counts.get(pid, 0) + 1
    for dup in docker_dups:
        pid = find_parent(dup)
        parent_of[dup.id] = pid

    # Reroute edges to parent containers and deduplicate parallel edges between same (src, tgt).
    rerouted = []
    seen_pairs: set[tuple[str, str]] = set()
    for edge in sorted(
        links,
        key=lambda e: (_EDGE_PRIORITY.get(e.kind, 9), e.source, e.target, e.id),
    ):
        src = parent_of.get(edge.source, edge.source)
        tgt = parent_of.get(edge.target, edge.target)
        if src == tgt or src not in kept_ids or tgt not in kept_ids:
            continue
        key = (src, tgt)
        if key in seen_pairs:
            continue
        seen_pairs.add(key)
        if src != edge.source or tgt != edge.target:
            rerouted.append(edge.model_copy(update={"source": src, "target": tgt}))
        else:
            rerouted.append(edge)

    return kept, rerouted, child_counts


def _select_overview_links(links, categories, limit):
    """Select up to `limit` overview edges, covering distinct connected nodes first."""
    ordered = sorted(
        links,
        key=lambda e: (_EDGE_PRIORITY.get(e.kind, 9), e.source, e.target, e.id),
    )
    selected = []
    chosen_ids = set()
    covered = set()

    def pick(edge):
        selected.append(edge)
        chosen_ids.add(edge.id)
        covered.add(edge.source)
        covered.add(edge.target)

    # Pass 1a: ensure cross-category / external / database / worker / frontend nodes connect first.
    for edge in ordered:
        if len(selected) >= limit:
            break
        src_cat = categories.get(edge.source)
        dst_cat = categories.get(edge.target)
        touches_key_cat = src_cat != dst_cat or dst_cat in {
            "database",
            "external",
            "worker",
            "messaging",
            "frontend",
        }
        if touches_key_cat and (edge.source not in covered or edge.target not in covered):
            pick(edge)

    # Pass 1b: cover any remaining uncovered nodes with at least one representative edge.
    for edge in ordered:
        if len(selected) >= limit:
            break
        if edge.id in chosen_ids:
            continue
        if edge.source not in covered or edge.target not in covered:
            pick(edge)

    # Pass 2: fill remaining budget with highest-priority edges.
    for edge in ordered:
        if len(selected) >= limit:
            break
        if edge.id not in chosen_ids:
            pick(edge)

    return selected


def _short_edge_label(edge):
    text = re.sub(r"\s+", " ", (edge.label or "").strip())
    if text.startswith("/"):
        parts = [
            seg
            for seg in text.split("/")
            if seg and not (seg.startswith("{") and seg.endswith("}")) and not seg.startswith(":")
        ]
        if parts and parts[0].lower() == "api":
            parts = parts[1:]
        if parts and re.fullmatch(r"v\d+", parts[0].lower()):
            parts = parts[1:]
        if parts:
            resource = parts[0]
            text = f"API · /{resource}" if len(resource) <= 15 else "Gọi API"
        else:
            text = "Gọi API"

    prefix = "AI · " if edge.assessment == "inferred" else ""
    raw = prefix + text
    limit = MAX_EDGE_LABEL_LENGTH
    if len(raw) <= limit:
        return raw

    # Avoid awkward mid-name truncation on "PROTO → long-service-name" edges:
    # the destination card already shows its full name at the arrowhead.
    if " → " in text:
        proto = text.split(" → ", 1)[0].strip()
        candidate = prefix + proto
        if proto and len(candidate) <= limit:
            return candidate

    cut = raw[: limit - 1]
    if " " in cut and cut.rfind(" ") >= limit // 2:
        cut = cut[: cut.rfind(" ")]
    return cut.rstrip(" ·-/({[") + "…"


def _inject_edge_legend(html: str, present_variants: set[str]) -> str:
    """Place a native edge-style legend for only the edge styles actually rendered."""
    if not present_variants:
        return html

    vb_match = re.search(
        r'(<svg\b[^>]*\bviewBox=")0 0 (\d+(?:\.\d+)?) (\d+(?:\.\d+)?)(")',
        html,
    )
    leg_match = re.search(
        r'(<g\b[^>]*\bdata-legend=""[^>]*>[\s\S]*?)(</g>\s*</svg>)',
        html,
    )
    if not vb_match or not leg_match:
        return html

    catalog = [
        ("default", "a-default", 'fill="var(--arrow)"', "Kết nối trực tiếp"),
        ("dashed", "a-dashed", 'class="m-dashed"', "Cấu hình / Suy luận"),
        ("security", "a-security", 'class="m-security"', "Xác thực &amp; phân quyền"),
        ("emphasis", "a-emphasis", 'class="m-emphasis"', "Luồng chính"),
    ]
    items = [
        (kind, cls, head, label, int(round(27 + len(label.replace("&amp;", "&")) * 6.8 + 28)))
        for kind, cls, head, label in catalog
        if kind in present_variants
    ]
    if not items:
        return html

    width = float(vb_match.group(2))
    height = float(vb_match.group(3))
    legend_body = leg_match.group(1)

    baselines = [
        float(y) for y in re.findall(r'data-legend-baseline="(\d+(?:\.\d+)?)"', legend_body)
    ]
    if not baselines:
        baselines = [
            float(y) for y in re.findall(r'<text\b[^>]*\by="(\d+(?:\.\d+)?)"', legend_body)
        ]
    base_y = max(baselines) if baselines else max(height - 16.0, 24.0)

    x_match = re.search(r'data-legend-x="(\d+(?:\.\d+)?)"', legend_body)
    start_x = float(x_match.group(1)) if x_match else 40.0

    rows: list[list[tuple[str, str, str, str, int]]] = []
    cur_row: list[tuple[str, str, str, str, int]] = []
    cur_w = 0
    max_row_w = max(width - start_x - 20, 420.0)
    for item in items:
        if cur_row and cur_w + item[4] > max_row_w:
            rows.append(cur_row)
            cur_row = [item]
            cur_w = item[4]
        else:
            cur_row.append(item)
            cur_w += item[4]
    if cur_row:
        rows.append(cur_row)

    extra_h = 26 * len(rows) + 4
    new_height = int(round(height + extra_h))
    min_w = int(round(start_x + max(sum(i[4] for i in r) for r in rows) + 20))
    new_width = int(round(max(width, min_w)))

    parts = ['\n          <g data-edge-legend="">']
    for r_idx, row in enumerate(rows):
        y = int(round(base_y + 24 + r_idx * 22))
        line_y = y - 3
        cur_x = int(round(start_x))
        for kind, line_cls, head_attr, label, item_w in row:
            sw_x2 = cur_x + 18
            parts.append(
                f'\n            <g data-edge-legend-kind="{kind}">'
                f'<line x1="{cur_x}" y1="{line_y}" x2="{sw_x2}" y2="{line_y}" '
                f'class="{line_cls}" stroke-width="1.6"/>'
                f'<polygon points="{sw_x2 - 2},{line_y - 3} {sw_x2 + 4},{line_y} '
                f'{sw_x2 - 2},{line_y + 3}" {head_attr}/>'
                f'<text x="{cur_x + 28}" y="{y}" class="t-muted" font-size="10" '
                f'font-weight="500">{label}</text></g>'
            )
            cur_x += item_w
    parts.append("\n          </g>\n        ")
    edge_legend_svg = "".join(parts)

    html = html[: leg_match.start(2)] + edge_legend_svg + html[leg_match.start(2) :]
    html = re.sub(
        r'(<svg\b[^>]*\bviewBox=")0 0 \d+(?:\.\d+)? \d+(?:\.\d+)?(")',
        rf"\g<1>0 0 {new_width} {new_height}\g<2>",
        html,
        count=1,
    )
    return html


def detect_overview_model(nodes, links):
    """Choose vertical Service Tree (Web/Microservices) or horizontal Pipeline (CLI/Lib/Tool)."""
    has_service_runtime = any(
        (n.category == "backend" and n.assessment != "inferred")
        or n.category in {"database", "messaging", "mobile", "worker"}
        for n in nodes
    ) or any(e.kind == "request" for e in links)
    return "service-tree" if has_service_runtime else "pipeline"


def _compute_tiers(components, connections, node_categories, *, push_sinks_bottom=True):
    """Compute ordered topological tiers and isolated nodes from directed connections."""
    by_id = {c["id"]: c for c in components}
    adj = {cid: [] for cid in by_id}
    parents = {cid: [] for cid in by_id}
    for conn in connections:
        u, v = conn["from"], conn["to"]
        if u in by_id and v in by_id and u != v:
            adj[u].append(v)
            parents[v].append(u)

    state = {}
    dag_edges = []

    def dfs(u):
        state[u] = 1
        for v in adj[u]:
            if state.get(v) == 1:
                continue
            dag_edges.append((u, v))
            if state.get(v) is None:
                dfs(v)
        state[u] = 2

    for cid in by_id:
        if state.get(cid) is None:
            dfs(cid)

    in_deg = {cid: len(parents[cid]) for cid in by_id}
    out_deg = {cid: len(adj[cid]) for cid in by_id}
    connected = [cid for cid in by_id if in_deg[cid] > 0 or out_deg[cid] > 0]
    isolated = [cid for cid in by_id if in_deg[cid] == 0 and out_deg[cid] == 0]

    tier = {cid: 0 for cid in connected}
    for _ in range(len(connected)):
        changed = False
        for u, v in dag_edges:
            if tier[u] + 1 > tier[v]:
                tier[v] = tier[u] + 1
                changed = True
        if not changed:
            break

    if push_sinks_bottom:
        sink_cats = {"database", "external", "messaging"}
        non_sink_tiers = [
            tier[cid]
            for cid in connected
            if not (out_deg[cid] == 0 and node_categories.get(cid) in sink_cats)
        ]
        bottom_tier = (max(non_sink_tiers) + 1) if non_sink_tiers else 0
        for cid in connected:
            if out_deg[cid] == 0 and node_categories.get(cid) in sink_cats:
                tier[cid] = max(tier[cid], bottom_tier)

    tiers = {}
    for cid in connected:
        tiers.setdefault(tier[cid], []).append(cid)

    ordered_tiers = []
    pos_index = {}
    for t in sorted(tiers):
        items = tiers[t]
        if t == 0:
            ordered = sorted(items, key=lambda cid: (-out_deg[cid], by_id[cid]["label"]))
        else:

            def parent_barycenter(cid):
                px = [pos_index[p] for p in parents[cid] if p in pos_index]
                return sum(px) / len(px) if px else 0.0

            ordered = sorted(
                items,
                key=lambda cid: (parent_barycenter(cid), -out_deg[cid], by_id[cid]["label"]),
            )
        for i, cid in enumerate(ordered):
            pos_index[cid] = float(i)
        ordered_tiers.append(ordered)

    ordered_iso = sorted(isolated, key=lambda cid: by_id[cid]["label"])
    return by_id, ordered_tiers, ordered_iso


def _hierarchical_layout(components, connections, node_categories):
    """Model 1: Top-down Service Tree for Web / Microservices repositories."""
    by_id, ordered_tiers, ordered_iso = _compute_tiers(
        components, connections, node_categories, push_sinks_bottom=True
    )
    rows = []
    for ordered in ordered_tiers:
        for start in range(0, len(ordered), 5):
            rows.append(ordered[start : start + 5])
    for start in range(0, len(ordered_iso), 5):
        rows.append(ordered_iso[start : start + 5])

    card_w, card_h = 250, 84
    x_step, y_step = 310, 210
    max_cols = max((len(row) for row in rows), default=1)
    max_width = (max_cols - 1) * x_step + card_w
    for row_idx, row in enumerate(rows):
        row_width = (len(row) - 1) * x_step + card_w
        x_start = 60 + (max_width - row_width) // 2
        y = 70 + row_idx * y_step
        for col_idx, cid in enumerate(row):
            member = by_id[cid]
            member["pos"] = [x_start + col_idx * x_step, y]
            member["size"] = [card_w, card_h]
            if len(member["label"]) > 38:
                member["label"] = member["label"][:35] + "…"


def _pipeline_layout(components, connections, node_categories):
    """Model 2: Left-to-right Pipeline for CLI / Library / Tool repositories."""
    by_id, ordered_tiers, ordered_iso = _compute_tiers(
        components, connections, node_categories, push_sinks_bottom=False
    )
    cols = []
    for ordered in ordered_tiers:
        for start in range(0, len(ordered), 4):
            cols.append(ordered[start : start + 4])
    for start in range(0, len(ordered_iso), 4):
        cols.append(ordered_iso[start : start + 4])

    card_w, card_h = 250, 84
    x_step, y_step = 340, 165
    max_rows = max((len(col) for col in cols), default=1)
    max_height = (max_rows - 1) * y_step + card_h
    for col_idx, col in enumerate(cols):
        col_height = (len(col) - 1) * y_step + card_h
        y_start = 70 + (max_height - col_height) // 2
        x = 60 + col_idx * x_step
        for row_idx, cid in enumerate(col):
            member = by_id[cid]
            member["pos"] = [x, y_start + row_idx * y_step]
            member["size"] = [card_w, card_h]
            if len(member["label"]) > 38:
                member["label"] = member["label"][:35] + "…"


_SUBLABEL_EXT_LANG = {
    ".ts": "TS",
    ".tsx": "TS",
    ".js": "JS",
    ".mjs": "JS",
    ".cjs": "JS",
    ".jsx": "JS",
    ".py": "Python",
    ".go": "Go",
    ".java": "Java",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".php": "PHP",
    ".rs": "Rust",
    ".cs": "C#",
    ".rb": "Ruby",
    ".cpp": "C++",
    ".cc": "C++",
    ".c": "C",
    ".swift": "Swift",
    ".dart": "Dart",
    ".ex": "Elixir",
    ".exs": "Elixir",
}
_FRAMEWORK_LANG = {
    "express": "JS",
    "fastify": "JS",
    "koa": "JS",
    "hapi": "JS",
    "node.js": "JS",
    "nestjs": "TS",
    "react": "JS",
    "next.js": "JS",
    "vue": "JS",
    "nuxt": "JS",
    "angular": "TS",
    "svelte": "JS",
    "astro": "TS",
    "flask": "Python",
    "fastapi": "Python",
    "django": "Python",
    "tornado": "Python",
    "starlette": "Python",
    "celery": "Python",
    "spring boot": "Java",
    "quarkus": "Java",
    "micronaut": "Java",
    "gin": "Go",
    "echo": "Go",
    "fiber": "Go",
    "laravel": "PHP",
    "symfony": "PHP",
    "rails": "Ruby",
    "sinatra": "Ruby",
    "asp.net": "C#",
    ".net": "C#",
    "actix": "Rust",
    "axum": "Rust",
}
_LANG_SHORT = {
    "javascript": "JS",
    "typescript": "TS",
    "python": "Python",
    "go": "Go",
    "golang": "Go",
    "java": "Java",
    "kotlin": "Kotlin",
    "php": "PHP",
    "rust": "Rust",
    "c#": "C#",
    "ruby": "Ruby",
    "c++": "C++",
    "c": "C",
    "swift": "Swift",
    "dart": "Dart",
    "elixir": "Elixir",
}
_APP_SERVICE_CATEGORIES = frozenset({"backend", "frontend", "worker", "mobile", "cli", "pipeline"})


def _format_service_sublabel(node, proofs: dict, child_count: int) -> str:
    """Format Archify card sublabel so every app service explicitly displays its language."""
    tech = (node.technology or "").strip()
    base = tech
    if (
        node.category in _APP_SERVICE_CATEGORIES
        or (node.category == "infrastructure" and tech.casefold() in _FRAMEWORK_LANG)
    ) and tech not in {
        "Logical module",
        "Logical service",
    }:
        low = tech.casefold()
        # 1. Normalize standalone language names (e.g. JavaScript -> JS, TypeScript -> TS).
        if low in _LANG_SHORT:
            base = _LANG_SHORT[low]
        elif " · " in tech:
            base = tech
        else:
            # 2. Infer language from the component's evidence file extensions first.
            ev_lang = None
            for eid in node.evidence_ids:
                ev = proofs.get(eid)
                if not ev or not ev.path:
                    continue
                ext = Path(ev.path).suffix.casefold()
                if ext in _SUBLABEL_EXT_LANG:
                    ev_lang = _SUBLABEL_EXT_LANG[ext]
                    break
            lang = ev_lang or _FRAMEWORK_LANG.get(low)
            if lang:
                if tech in {"Docker service", ""}:
                    base = lang
                elif lang.casefold() not in low:
                    base = f"{lang} · {tech}"
    return f"{base} · {child_count} module con" if child_count else base


def native_candidate(document, view="overview", group=None):
    selected = next((v for v in document.views if v.id == view), None)
    if selected is None:
        raise ValueError("architecture_view_not_found")
    allowed = set(selected.component_ids)
    if group:
        chosen = next((g for g in document.groups if g.id == group), None)
        if chosen is None:
            raise ValueError("architecture_group_not_found")
        allowed &= set(chosen.component_ids)
        # Neighbor handoffs remain visible when opening a subsystem.
        adjacent = {
            e.target if e.source in allowed else e.source
            for e in document.relationships
            if e.id in selected.relationship_ids and (e.source in allowed or e.target in allowed)
        }
        allowed |= adjacent
    nodes = [n for n in document.components if n.id in allowed][:150]
    truncated = len(allowed) > len(nodes)
    shown = {n.id for n in nodes}
    links = [
        e
        for e in document.relationships
        if e.id in selected.relationship_ids and {e.source, e.target} <= shown
    ]
    child_counts: dict[str, int] = {}
    if view == "overview" and not group and len(links) >= 2:
        nodes, links, child_counts = _collapse_to_c4_containers(nodes, links)
        shown = {n.id for n in nodes}
    if view == "overview" and not group and len(links) > MAX_OVERVIEW_CONNECTIONS:
        links = _select_overview_links(
            links, {n.id: n.category for n in nodes}, MAX_OVERVIEW_CONNECTIONS
        )
    if view == "overview" and not group and len(links) >= 2:
        connected_ids = {e.source for e in links} | {e.target for e in links}
        connected_nodes = [n for n in nodes if n.id in connected_ids]
        if connected_nodes:
            nodes = connected_nodes
            shown = {n.id for n in nodes}
    proofs = {p.id: p for p in document.evidence}
    candidate = {
        "schema_version": 1,
        "diagram_type": "architecture",
        "meta": {
            "title": document.title,
            "subtitle": selected.label,
            "output": "architecture.html",
            "quality_profile": "showcase",
            "animation": "none",
            "feedback_links": False,
        },
        "layout": {"mode": "auto"},
        "components": [
            {
                "id": n.id,
                "label": n.label,
                "explanation": n.role,
                "sublabel": _format_service_sublabel(n, proofs, child_counts.get(n.id, 0)),
                "tag": "AI suy luận"
                if n.assessment == "inferred"
                else "Tài liệu mô tả"
                if n.assessment == "documented"
                else "Cấu hình"
                if n.basis == "configuration"
                else "Mã nguồn"
                if n.basis == "source"
                else "Tài liệu",
                "type": {
                    "infrastructure": "cloud",
                    "worker": "backend",
                    "messaging": "messagebus",
                    "library": "external",
                    "tooling": "external",
                    "mobile": "frontend",
                    "cli": "backend",
                    "pipeline": "backend",
                    "documentation": "external",
                    "other": "external",
                }.get(n.category, n.category),
                "sources": [
                    {
                        "path": proofs[k].path,
                        "line": proofs[k].line_start,
                        "end_line": proofs[k].line_end,
                    }
                    for k in n.evidence_ids[:3]
                ],
            }
            for n in nodes
        ],
        "connections": [
            {
                "id": e.id,
                "from": e.source,
                "to": e.target,
                "label": _short_edge_label(e),
                "variant": "dashed"
                if e.kind in {"configuration", "deployment"} or e.assessment == "inferred"
                else "security"
                if e.kind == "authorization"
                else "default",
            }
            for e in links
        ],
        # Native region frames supply grouping geometry only. The host adapter
        # retypes them as presentation groups, distinct from deployment boundaries.
        "boundaries": [
            {
                "kind": "region",
                "label": g.label,
                "wraps": [i for i in g.component_ids if i in shown],
            }
            for g in document.groups
            if set(g.component_ids) & shown
        ],
    }
    candidate["meta"]["subtitle"] = selected.label + " · " + document.commit
    # Source verification belongs to the owned Git-blob store. Native Archify's
    # --repo-root verifier requires a local Git checkout; web snapshots never
    # materialize a .git directory. Enrich explanation with the primary source path
    # before removing sources so Semantic Passport shows where the node lives.
    for component in candidate["components"]:
        sources = component.pop("sources", None) or []
        if sources:
            first = sources[0]
            ref = f"{first['path']}:{first['line']}–{first['end_line']}"
            if ref not in component["explanation"]:
                component["explanation"] = f"{component['explanation']}\nNguồn: {ref}"
    if view == "overview" and len(links) >= 2 and not group:
        model = detect_overview_model(nodes, links)
        model_label = "Cây dịch vụ" if model == "service-tree" else "Luồng xử lý (Pipeline)"
        candidate["meta"]["subtitle"] = f"{selected.label} · {model_label} · {document.commit}"
        candidate["boundaries"] = []
        layout_fn = _pipeline_layout if model == "pipeline" else _hierarchical_layout
        layout_fn(
            candidate["components"],
            candidate["connections"],
            {n.id: n.category for n in nodes},
        )
    elif len(nodes) > 8:
        # Deterministic group packing avoids exponential placement searches in
        # mixed deployment graphs while leaving generous lanes so Archify can
        # place edge labels without falling back to the unlabeled variant.
        by_id = {n["id"]: n for n in candidate["components"]}
        x = 60
        y = 70
        row_height = 0
        x_step, y_step = 440, 220
        for index, boundary in enumerate(candidate["boundaries"]):
            members = [by_id[k] for k in boundary["wraps"]]
            columns = 2 if len(members) > 4 else 1
            if index and index % 2 == 0:
                x = 60
                y += row_height + 220
                row_height = 0
            for offset, member in enumerate(members):
                member["pos"] = [
                    x + (offset % columns) * x_step,
                    y + (offset // columns) * y_step,
                ]
                member["size"] = [260, 88]
                if len(member["label"]) > 38:
                    member["label"] = member["label"][:35] + "…"
            row_height = max(row_height, ((len(members) + columns - 1) // columns) * y_step)
            x += columns * x_step + 220
    return candidate, truncated


def render_native(document, view="overview", group=None):
    return _render_native_cached(document.model_dump_json(), view, group).copy()


@lru_cache(maxsize=16)
def _render_native_cached(serialized, view, group):
    if not _RENDER_SLOTS.acquire(timeout=20):
        raise ValueError("architecture_render_busy")
    try:
        return _render_native(serialized, view, group)
    finally:
        _RENDER_SLOTS.release()


def _render_native(serialized, view, group):
    from smartregression.contracts.architecture_system import SystemDocument

    document = SystemDocument.model_validate_json(serialized)
    candidate, truncated = native_candidate(document, view, group)
    if not candidate["components"]:
        return {"html": "", "nonce": "", "truncated": False, "components": 0}
    node = shutil.which("node")
    if not node:
        raise ValueError("diagram_runtime_unavailable")
    root = Path(__file__).resolve().parents[4] / "var/architecture-render"
    if any(p.is_symlink() or p.is_junction() for p in (root, *root.parents)):
        raise ValueError("unsafe_workspace")
    root.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root) as directory:
        source, output = Path(directory) / "candidate.json", Path(directory) / "architecture.html"
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP"}
        }
        env["ARCHIFY_DIAGNOSTIC_FORMAT"] = "json"
        css = ["[data-node-id],[data-edge-from]{transition:opacity .25s ease}"]
        for index, boundary in enumerate(candidate["boundaries"]):
            category = next(g.category for g in document.groups if g.label == boundary["label"])
            color = PALETTE[category]
            selector = f'[data-composition-frame-id="{index}"]'
            css.append(
                f"{selector}{{stroke:{color}!important;"
                f"fill:color-mix(in srgb,{color} 4%,transparent)!important}}"
                f"g{selector} text{{fill:{color}!important}}"
            )
        env["SMARTREGRESSION_NATIVE_STYLE"] = "".join(css)

        def run_renderer(cand, timeout: float = 45):
            source.write_text(json.dumps(cand, ensure_ascii=False), "utf-8")
            return bounded_command(
                [
                    node,
                    "--max-old-space-size=512",
                    str(RUNTIME / "renderers/architecture/render-architecture.mjs"),
                    str(source),
                    str(output),
                    "--html-stdout",
                ],
                timeout,
                2_000_000,
                env=env,
            )

        def _try_variants(base_cand):
            variants: list[tuple[dict, float]] = [(base_cand, 45)]
            relaxed = json.loads(json.dumps(base_cand))
            relaxed["meta"]["quality_profile"] = "standard"
            variants.append((relaxed, 25))

            # Preserve edge labels via spacious layouts before falling back to unlabeled mode.
            hierarchical_labeled = json.loads(json.dumps(relaxed))
            hierarchical_labeled["boundaries"] = []
            _hierarchical_layout(
                hierarchical_labeled["components"],
                hierarchical_labeled["connections"],
                {n.id: n.category for n in document.components},
            )
            variants.append((hierarchical_labeled, 25))

            auto_labeled = json.loads(json.dumps(relaxed))
            auto_labeled["boundaries"] = []
            for comp in auto_labeled["components"]:
                comp.pop("pos", None)
                comp.pop("size", None)
            variants.append((auto_labeled, 20))

            compact = json.loads(json.dumps(relaxed))
            for conn in compact["connections"]:
                conn["label"] = ""
            variants.append((compact, 20))

            hierarchical = json.loads(json.dumps(compact))
            hierarchical["boundaries"] = []
            _hierarchical_layout(
                hierarchical["components"],
                hierarchical["connections"],
                {n.id: n.category for n in document.components},
            )
            variants.append((hierarchical, 20))

            auto_spread = json.loads(json.dumps(compact))
            auto_spread["boundaries"] = []
            for comp in auto_spread["components"]:
                comp.pop("pos", None)
                comp.pop("size", None)
            variants.append((auto_spread, 15))

            for cap in (MAX_OVERVIEW_CONNECTIONS, 12, 8):
                if len(auto_spread["connections"]) > cap:
                    trimmed = json.loads(json.dumps(auto_spread))
                    trimmed["connections"] = trimmed["connections"][:cap]
                    variants.append((trimmed, 15))

            last_err = None
            for attempt, timeout in variants:
                try:
                    return run_renderer(attempt, timeout=timeout)
                except (CommandFailure, subprocess.TimeoutExpired) as exc:
                    last_err = exc
            assert last_err is not None
            raise last_err

        raw = _try_variants(candidate)
        html = raw.decode("utf-8").replace("\r\n", "\n")
    html = localize_controls(html)
    present_variants = {str(conn.get("variant") or "default") for conn in candidate["connections"]}
    html = _inject_edge_legend(html, present_variants)
    # Only pinned viewer programs may receive CSP permission. Never hash arbitrary
    # scripts from rendered repository/model labels into the executable allowlist.
    trusted = re.findall(
        r"<script\s*>([\s\S]*?)</script>",
        (RUNTIME / "assets/template.html").read_text("utf-8"),
        re.I,
    )
    programs = []
    for attrs, script in re.findall(r"<script\b([^>]*)>([\s\S]*?)</script>", html, re.I):
        if 'type="application/json"' in attrs:
            json.loads(script)
        elif attrs.strip():
            raise ValueError("architecture_untrusted_script")
        else:
            programs.append(script)
    if len(trusted) != 2 or programs != trusted:
        raise ValueError("architecture_untrusted_script")
    marker = "function serializeSvg(scale, opts) {"
    hook = (
        "window.__smartRegressionPrintSvg=function(){"
        "return serializeSvg(1,{theme:'light'}).svgString;};\n"
    )
    if trusted[1].count(marker) != 1:
        raise ValueError("architecture_untrusted_script")
    patched = trusted[1].replace(marker, hook + marker, 1)
    html = html.replace(trusted[1], patched, 1)
    trusted[1] = patched
    # Patch only structural frame attributes/styles. Upstream card/routing/viewer
    # remain native and pinned; canonical groups retain their true semantic type.
    css = ["[data-node-id],[data-edge-from]{transition:opacity .25s ease}"]
    for index, boundary in enumerate(candidate["boundaries"]):
        category = next(g.category for g in document.groups if g.label == boundary["label"])
        color = PALETTE[category]
        selector = f'[data-composition-frame-id="{index}"]'
        css.append(
            f"{selector}{{stroke:{color}!important;"
            f"fill:color-mix(in srgb,{color} 4%,transparent)!important}}"
            f"g{selector} text{{fill:{color}!important}}"
        )
    html = html.replace(
        'data-composition-frame-kind="region"', 'data-composition-frame-kind="subsystem"'
    )
    nonce = secrets.token_hex(16)
    bridge = """(()=>{'use strict';const nonce=NONCE;let silent=false;let manualTheme=false;
 const applyTheme=(theme)=>{
  if(!['light','dark'].includes(theme))return;
  document.documentElement.dataset.theme=theme;
  delete document.body.dataset.theme;
  const btn=document.getElementById('btn-theme');
  if(btn)btn.setAttribute('aria-pressed',theme==='light'?'true':'false');
  const lbl=document.getElementById('theme-label');
  if(lbl)lbl.textContent=theme==='dark'?'Chế độ tối':'Chế độ sáng';
 };
 const byAttr=(sel,attr,val)=>Array.from(
  document.querySelectorAll(sel)).find(el=>el.getAttribute(attr)===val)||null;
 document.addEventListener('click',e=>{
  if(silent)return;
  const present=e.target.closest('#btn-present');
  if(present){e.preventDefault();e.stopImmediatePropagation();
   parent.postMessage({type:'architecture-fullscreen',nonce},'*');return;}
  const themeBtn=e.target.closest('#btn-theme');
  if(themeBtn){e.preventDefault();e.stopImmediatePropagation();
   manualTheme=true;
   const next=document.documentElement.getAttribute('data-theme')==='dark'?'light':'dark';
   applyTheme(next);return;}
  const row=e.target.closest('.relationship-lens-row');
  if(row){parent.postMessage({type:'architecture-edge',nonce,
   id:row.getAttribute('data-relationship-id')||'',
   from:row.getAttribute('data-relationship-from')||'',
   to:row.getAttribute('data-relationship-to')||'',
   target:row.getAttribute('data-relationship-target')||''},'*');return;}
  const edge=e.target.closest('[data-edge-from][data-edge-to]');
  if(edge){parent.postMessage({type:'architecture-edge',nonce,
   id:edge.getAttribute('data-edge-id')||'',
   from:edge.getAttribute('data-edge-from')||'',
   to:edge.getAttribute('data-edge-to')||''},'*');return;}
  const node=e.target.closest('[data-node-id]');
  if(node)parent.postMessage({type:'architecture-node',nonce,
   id:node.getAttribute('data-node-id')},'*');
  const a=e.target.closest('a');if(a&&!a.hasAttribute('download'))e.preventDefault();},true);
 document.addEventListener('keydown',e=>{
  if(e.key==='Escape')parent.postMessage({type:'architecture-close',nonce},'*')});
 addEventListener('message',e=>{if(e.source!==parent||e.data?.nonce!==nonce)return;
  if(e.data.type==='architecture-theme'&&['light','dark'].includes(e.data.theme)){
   if(!manualTheme||e.data.force){applyTheme(e.data.theme);}
   if(window.__smartRegressionPrintSvg){try{
    parent.postMessage({type:'architecture-print',nonce,
     svg:window.__smartRegressionPrintSvg()},'*');
   }catch{}}}
  if(e.data.type==='architecture-focus'&&Array.isArray(e.data.ids)){
  const focusSet=new Set(e.data.ids);
  document.querySelectorAll('[data-node-id]').forEach(n=>{
   if(n.dataset.srLeafHidden==='1')return;
   n.style.opacity=focusSet.size&&!focusSet.has(n.getAttribute('data-node-id'))?'.22':'1';});
  document.querySelectorAll('[data-edge-from][data-edge-to]').forEach(ed=>{
   if(ed.dataset.srLeafHidden==='1')return;
   const f=ed.getAttribute('data-edge-from'),t=ed.getAttribute('data-edge-to');
   const hit=!focusSet.size||(focusSet.has(f)&&focusSet.has(t));
   ed.style.opacity=hit?'1':'.14';});}
  if(e.data.type==='architecture-leaves'&&Array.isArray(e.data.hiddenIds)){
  const hide=new Set(e.data.hiddenIds);
  document.querySelectorAll('[data-node-id]').forEach(n=>{
   const off=hide.has(n.getAttribute('data-node-id'));
   n.dataset.srLeafHidden=off?'1':'0';
   n.style.opacity=off?'0':'1';
   n.style.pointerEvents=off?'none':'';});
  document.querySelectorAll('[data-edge-from][data-edge-to]').forEach(ed=>{
   const off=hide.has(ed.getAttribute('data-edge-from'))||hide.has(ed.getAttribute('data-edge-to'));
   ed.dataset.srLeafHidden=off?'1':'0';
   ed.style.opacity=off?'0':'1';
   ed.style.pointerEvents=off?'none':'';});}
  if(e.data.type==='architecture-select'){
   const fire=(el,ev)=>{silent=true;try{el.dispatchEvent(ev);}finally{silent=false;}};
   const pickNode=id=>{
    const el=id?byAttr('svg [data-node-id]','data-node-id',id):null;
    if(el)fire(el,new MouseEvent('click',{bubbles:true}));
    return Boolean(el);
   };
   const findRow=()=>byAttr('.relationship-lens-row','data-relationship-id',e.data.edgeId)
    ||Array.from(document.querySelectorAll('.relationship-lens-row')).find(el=>
     (!e.data.fromId||el.getAttribute('data-relationship-from')===e.data.fromId)
     &&(!e.data.toId||el.getAttribute('data-relationship-to')===e.data.toId));
   const hitRow=row=>{if(row){
    fire(row,new MouseEvent('mouseenter',{bubbles:true}));
    fire(row,new MouseEvent('click',{bubbles:true}));}};
   if(e.data.edgeId){
    const openRow=findRow();
    if(openRow&&openRow.offsetParent!==null){hitRow(openRow);}
    else{if(e.data.fromId)pickNode(e.data.fromId);
     requestAnimationFrame(()=>{hitRow(findRow());});}
   }else if(e.data.nodeId){pickNode(e.data.nodeId);}
  }});})();""".replace("NONCE", json.dumps(nonce))
    extra = "<style>" + "".join(css) + "</style><script>" + bridge + "</script>"
    html = html.replace("</body>", extra + "</body>")
    hashes = [
        "'sha256-" + base64.b64encode(hashlib.sha256(s.encode()).digest()).decode() + "'"
        for s in [*trusted, bridge]
    ]
    policy = (
        "default-src 'none'; script-src "
        + " ".join(hashes)
        + "; style-src 'unsafe-inline'; img-src data: blob:"
        "; font-src data:; media-src blob:; connect-src '"
        "none'; base-uri 'none'; form-action 'none'; obje"
        "ct-src 'none'"
    )
    html = re.sub(
        r"<head\b[^>]*>",
        lambda m: (
            m[0]
            + '<meta http-equiv="Content-Security-Policy" content="'
            + policy.replace('"', "&quot;")
            + '">'
        ),
        html,
        count=1,
        flags=re.I,
    )
    return {
        "html": html,
        "nonce": nonce,
        "truncated": truncated,
        "components": len(candidate["components"]),
    }
