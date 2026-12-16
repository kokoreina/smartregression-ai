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

    kept_by_label = {c.label.strip().casefold(): c.id for c in kept}

    def find_parent(node):
        label_low = node.label.strip().casefold()
        # 1. Exact container prefix/suffix match for dotted logical sub-modules
        #    e.g. "course-service · server" -> "course-service",
        #    "web-client · pages" -> "web-client", "Service auth · user-service" -> "user-service".
        if " · " in label_low:
            parts = [part.strip() for part in label_low.split(" · ") if part.strip()]
            for part in parts:
                if part in kept_by_label:
                    return kept_by_label[part]
        if label_low in kept_by_label:
            return kept_by_label[label_low]
        # 2. Direct neighbor container linked via internal entrypoint/integration edge
        #    (never fold a backend module into a frontend caller via an API request edge).
        for edge in links:
            if edge.kind != "integration":
                continue
            if edge.source == node.id and edge.target in kept_ids:
                return edge.target
            if edge.target == node.id and edge.source in kept_ids:
                return edge.source
        if label_low.startswith("frontend") and "frontend" in by_cat:
            return by_cat["frontend"][0].id
        if node.category in by_cat:
            return by_cat[node.category][0].id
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

    # For multi-service microservice overviews, omit in-process auth libraries (JWT middleware)
    # so they do not clutter the service topology or trigger dense-graph fallbacks.
    backend_count = sum(1 for n in kept if n.category in {"backend", "worker"})
    if backend_count >= 2:
        kept = [n for n in kept if not (n.category == "security" and n.technology == "JWT")]
        kept_ids = {n.id for n in kept}

    # Reroute edges to parent containers and deduplicate parallel edges between same (src, tgt),
    # preserving any extracted static interactions from merged sub-edges.
    rerouted = []
    seen_edges: dict[tuple[str, str], object] = {}
    for edge in sorted(
        links,
        key=lambda e: (
            _EDGE_PRIORITY.get(e.kind, 9),
            0 if (e.source in kept_ids and e.target in kept_ids) else 1,
            0 if e.protocol else 1,
            e.source,
            e.target,
            e.id,
        ),
    ):
        src = parent_of.get(edge.source, edge.source)
        tgt = parent_of.get(edge.target, edge.target)
        if src == tgt or src not in kept_ids or tgt not in kept_ids:
            continue
        key = (src, tgt)
        existing = seen_edges.get(key)
        if existing is not None:
            updates: dict[str, object] = {}
            extra = getattr(edge, "interactions", None) or []
            if extra:
                cur = list(getattr(existing, "interactions", None) or [])
                seen_ix = {(i.operation, i.target, i.source_path, i.line) for i in cur}
                merged = list(cur)
                for ix in extra:
                    sig = (ix.operation, ix.target, ix.source_path, ix.line)
                    if sig not in seen_ix and len(merged) < 16:
                        seen_ix.add(sig)
                        merged.append(ix)
                if len(merged) != len(cur):
                    updates["interactions"] = merged
            extra_ev = getattr(edge, "evidence_ids", None) or []
            if extra_ev:
                cur_ev = list(getattr(existing, "evidence_ids", None) or [])
                merged_ev = list(cur_ev)
                for eid in extra_ev:
                    if eid not in merged_ev and len(merged_ev) < 12:
                        merged_ev.append(eid)
                if len(merged_ev) != len(cur_ev):
                    updates["evidence_ids"] = merged_ev
            if updates:
                updated = existing.model_copy(update=updates)
                idx_existing = rerouted.index(existing)
                rerouted[idx_existing] = updated
                seen_edges[key] = updated
            continue
        chosen = (
            edge.model_copy(update={"source": src, "target": tgt})
            if (src != edge.source or tgt != edge.target)
            else edge
        )
        seen_edges[key] = chosen
        rerouted.append(chosen)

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


def _format_protocol_label(protocol: str) -> str:
    raw = re.sub(r"\s+", " ", (protocol or "").strip())
    if not raw:
        return ""
    low = raw.casefold()
    if low == "http proxy":
        return "HTTP/proxy"
    if low in {"http/rest", "http", "rest"}:
        return "HTTP/REST"
    if low in {"https/rest", "https"}:
        return "HTTPS/REST"
    if "grpc" in low:
        return "gRPC"
    if "amqp" in low or "rabbit" in low:
        if "consumer" in low or "sub" in low:
            return "AMQP · Sub"
        if "producer" in low or "pub" in low:
            return "AMQP · Pub"
        return "AMQP"
    if "kafka" in low:
        if "consumer" in low or "sub" in low:
            return "Kafka · Sub"
        if "producer" in low or "pub" in low:
            return "Kafka · Pub"
        return "Kafka"
    if "redis" in low:
        return "Redis"
    if "postgres" in low or "mysql" in low or "mariadb" in low:
        return "SQL"
    if "mongo" in low:
        return "MongoDB"
    if "dynamo" in low:
        return "DynamoDB"
    if "opensearch" in low or "elastic" in low:
        return "OpenSearch"
    if "smtp" in low:
        return "SMTP"
    return raw[:18]


def _short_edge_label(edge):
    proto_badge = _format_protocol_label(getattr(edge, "protocol", "") or "")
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
            text = f"HTTP · /{resource}" if len(resource) <= 13 else (proto_badge or "HTTP/REST")
        else:
            text = proto_badge or "HTTP/REST"
    elif proto_badge:
        low_text = text.casefold()
        # Prefer explicit protocol labels (HTTP/REST, HTTP/proxy, gRPC, SQL, AMQP, Redis)
        # over vague generic Vietnamese phrases so call protocols remain legible on every edge.
        generic_prefixes = (
            "gọi ",
            "kết nối",
            "chuyển tiếp",
            "khởi tạo",
            "db ·",
            "cache ·",
            "async pub",
            "async sub",
            "event bus",
        )
        if (
            not text
            or len(text) > MAX_EDGE_LABEL_LENGTH
            or low_text.startswith(generic_prefixes)
            or " → " in text
        ):
            text = proto_badge
    elif not text:
        text = {
            "request": "HTTP/REST",
            "storage": "DB",
            "message": "Async",
            "integration": "HTTPS/REST",
            "authorization": "Auth",
        }.get(edge.kind, "")

    prefix = "AI · " if edge.assessment == "inferred" else ""
    raw = prefix + text
    limit = MAX_EDGE_LABEL_LENGTH
    if len(raw) <= limit:
        return raw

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
        ("default", "a-default", 'fill="var(--arrow)"', "Kết nối trực tiếp (đồng bộ)"),
        ("dashed", "a-dashed", 'class="m-dashed"', "Bất đồng bộ / Có điều kiện"),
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


def _relabel_svg_legend(html: str) -> str:
    """Rename Archify legend labels to Microservice terminology with clean horizontal spacing."""
    label_map = {
        "frontend": "Client App",
        "backend": "Service",
        "cloud": "Gateway / Edge",
        "external": "External Service",
    }
    leg_match = re.search(
        r'(<g\b[^>]*\bdata-legend=""[^>]*>)([\s\S]*?)(</g>\s*</svg>)',
        html,
    )
    if not leg_match:
        return html
    legend_inner = leg_match.group(2)
    item_re = re.compile(r'(<g\b[^>]*\bdata-legend-semantic-kind="([^"]+)"[^>]*>)([\s\S]*?)(</g>)')
    cur_x = 40
    gap = 24

    def _replace_item(m: re.Match[str]) -> str:
        nonlocal cur_x
        open_tag, kind, body, close_tag = m.group(1), m.group(2), m.group(3), m.group(4)
        new_label = label_map.get(kind.casefold())
        if new_label:
            open_tag = re.sub(
                r'data-legend-label="[^"]*"',
                f'data-legend-label="{new_label}"',
                open_tag,
            )
            body = re.sub(
                r"(<text\b[^>]*>)[^<]*(</text>)",
                rf"\g<1>{new_label}\g<2>",
                body,
                count=1,
            )
        text_m = re.search(r"<text\b[^>]*>([^<]*)</text>", body)
        display_text = text_m.group(1) if text_m else kind
        item_w = max(72, int(round(28 + len(display_text) * 6.8 + 14)))
        open_tag = re.sub(r'data-legend-x="\d+"', f'data-legend-x="{cur_x}"', open_tag)
        open_tag = re.sub(r'data-legend-width="\d+"', f'data-legend-width="{item_w}"', open_tag)
        body = re.sub(r'(<rect\b[^>]*\bx=")\d+(")', rf"\g<1>{cur_x}\g<2>", body, count=1)
        body = re.sub(r'(<text\b[^>]*\bx=")\d+(")', rf"\g<1>{cur_x + 22}\g<2>", body, count=1)
        cur_x += item_w + gap
        return f"{open_tag}{body}{close_tag}"

    updated_inner = item_re.sub(_replace_item, legend_inner)
    return html[: leg_match.start(2)] + updated_inner + html[leg_match.end(2) :]


def _hierarchical_layout(components, connections, node_categories, *, x_step=310, y_step=185):
    """Model 1: Layered Microservices Layout (Client App -> Edge/Gateway -> Services -> Data)."""
    by_id = {c["id"]: c for c in components}
    parents: dict[str, list[str]] = {cid: [] for cid in by_id}
    children: dict[str, list[str]] = {cid: [] for cid in by_id}
    for conn in connections:
        u, v = conn["from"], conn["to"]
        if u in by_id and v in by_id and u != v:
            children[u].append(v)
            parents[v].append(u)

    def _edge_subrank(cid: str) -> int:
        comp = by_id[cid]
        low = f"{comp.get('label', '')} {comp.get('sublabel', '')}".casefold()
        if any(
            k in low
            for k in ("cdn", "cloudfront", "cloudflare", "load balancer", "alb", "nginx", "ingress")
        ):
            return 0
        return 1

    tier_client: list[str] = []
    tier_edge_outer: list[str] = []
    tier_edge_inner: list[str] = []
    tier_services: list[str] = []
    tier_data: list[str] = []

    def _is_gateway_service(cid: str) -> bool:
        comp = by_id[cid]
        low = f"{comp.get('label', '')} {comp.get('sublabel', '')}".casefold()
        return any(
            k in low
            for k in (
                "gateway",
                "bff",
                "ingress",
                "proxy",
                "nginx",
                "envoy",
                "traefik",
                "kong",
                "zuul",
                "eureka",
                "load balancer",
                "alb",
                "cdn",
            )
        )

    for cid in by_id:
        cat = node_categories.get(cid, "")
        if cat in {"frontend", "mobile"}:
            tier_client.append(cid)
        elif cat == "infrastructure" or (cat == "backend" and _is_gateway_service(cid)):
            if _edge_subrank(cid) == 0:
                tier_edge_outer.append(cid)
            else:
                tier_edge_inner.append(cid)
        elif cat in {"backend", "worker", "security", "cli", "pipeline"}:
            tier_services.append(cid)
        else:
            tier_data.append(cid)

    # Fallback to topological layout only if repo has no layered separation at all.
    if not tier_client and not tier_edge_outer and not tier_edge_inner and not tier_data:
        by_id, ordered_tiers, ordered_iso = _compute_tiers(
            components, connections, node_categories, push_sinks_bottom=True
        )
        rows = []
        for ordered in ordered_tiers:
            for start in range(0, len(ordered), 5):
                rows.append(ordered[start : start + 5])
        for start in range(0, len(ordered_iso), 5):
            rows.append(ordered_iso[start : start + 5])
    else:
        tier_client.sort(key=lambda cid: (-len(children[cid]), by_id[cid]["label"].casefold()))
        tier_edge_outer.sort(key=lambda cid: (by_id[cid]["label"].casefold(),))
        tier_edge_inner.sort(key=lambda cid: (-len(children[cid]), by_id[cid]["label"].casefold()))

        # Order horizontal services so tightly connected / high-fanout services sit together.
        service_set = set(tier_services)
        tier_services.sort(
            key=lambda cid: (
                -sum(1 for t in children[cid] if node_categories.get(t) == "database"),
                -len(children[cid]),
                by_id[cid]["label"].casefold(),
            )
        )
        # Re-arrange services to keep callers adjacent to callees (centered highest-degree).
        if len(tier_services) >= 3:
            ordered_svcs: list[str] = []
            remaining = list(tier_services)
            first = remaining.pop(0)
            ordered_svcs.append(first)
            while remaining:
                last = ordered_svcs[-1]
                nxt = max(
                    remaining,
                    key=lambda cid: (
                        int(cid in children[last] or last in children[cid]),
                        len(set(children[cid]) & service_set),
                        -tier_services.index(cid),
                    ),
                )
                remaining.remove(nxt)
                ordered_svcs.append(nxt)
            tier_services = ordered_svcs

        # Build horizontal rows (services up to 5/row, data/queue/external up to 6/row).
        rows: list[list[str]] = []
        for grp, cap in (
            (tier_client, 4),
            (tier_edge_outer, 4),
            (tier_edge_inner, 4),
            (tier_services, 5),
        ):
            for start in range(0, len(grp), cap):
                rows.append(grp[start : start + cap])

        # Compute provisional X index of upper nodes so Data/Queue/External align directly below!
        upper_x: dict[str, float] = {}
        for row in rows:
            n = len(row)
            for idx, cid in enumerate(row):
                upper_x[cid] = (idx - (n - 1) / 2.0) if n > 1 else 0.0

        def _data_barycenter(cid: str) -> tuple[int, float, str]:
            cat = node_categories.get(cid, "")
            is_ext = 1 if cat == "external" else 0
            callers = [upper_x[p] for p in parents[cid] if p in upper_x]
            if not callers:
                callers = [upper_x[c] for c in children[cid] if c in upper_x]
            avg_x = sum(callers) / len(callers) if callers else 99.0
            return (is_ext, avg_x, by_id[cid]["label"].casefold())

        tier_data.sort(key=_data_barycenter)
        for start in range(0, len(tier_data), 6):
            rows.append(tier_data[start : start + 6])

    card_w, card_h = 264, 86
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


def _native_candidate_with_links(document, view="overview", group=None):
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
        cat_by_id = {n.id: n.category for n in nodes}
        # Avoid redundant bidirectional double-lines between Client App <-> Gateway/Edge
        # (keep browser -> gateway traffic direction when both exist).
        client_to_edge = {
            (e.source, e.target)
            for e in links
            if cat_by_id.get(e.source) in {"frontend", "mobile"}
            and cat_by_id.get(e.target) == "infrastructure"
        }
        if client_to_edge:
            links = [
                e
                for e in links
                if not (
                    cat_by_id.get(e.source) == "infrastructure"
                    and cat_by_id.get(e.target) in {"frontend", "mobile"}
                    and (e.target, e.source) in client_to_edge
                )
            ]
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
    nodes_by_id = {n.id: n for n in nodes}

    def _edge_variant(e) -> str:
        if e.kind == "authorization":
            return "security"
        target_node = nodes_by_id.get(e.target)
        cond_low = (getattr(e, "condition", "") or "").casefold()
        is_conditional = any(
            kw in cond_low
            for kw in ("điều kiện", "fallback", "optional", "khi ", "nếu ", "tùy chọn")
        )
        if (
            e.kind in {"message", "configuration", "deployment"}
            or e.assessment == "inferred"
            or (target_node is not None and target_node.category == "external")
            or is_conditional
        ):
            return "dashed"
        return "default"

    def _build_static_node_explanation(comp) -> str:
        paragraphs: list[str] = []
        primary_sources = [proofs[k] for k in comp.evidence_ids[:2] if k in proofs]
        tech = f" · {comp.technology}" if comp.technology else ""
        head_lines = [f"{comp.label}{tech}"]
        if primary_sources:
            first = primary_sources[0]
            ref = f"{first.path}:{first.line_start}–{first.line_end}"
            head_lines.append(f"Nguồn: {ref}")
        paragraphs.append("\n".join(head_lines))

        out_edges = [
            e for e in links if e.source == comp.id and (getattr(e, "interactions", None) or [])
        ]
        if out_edges:
            out_lines = ["Gọi ra ngoài:"]
            for edge in out_edges[:8]:
                peer = nodes_by_id.get(edge.target)
                peer_label = peer.label if peer else edge.target
                out_lines.append(f"→ {peer_label}:")
                ixs = getattr(edge, "interactions", None) or []
                for ix in ixs[:3]:
                    out_lines.append(f"  • {ix.summary}")
                if len(ixs) > 3:
                    out_lines.append(f"  • … và {len(ixs) - 3} lời gọi khác")
            paragraphs.append("\n".join(out_lines))

        in_edges = [
            e for e in links if e.target == comp.id and (getattr(e, "interactions", None) or [])
        ]
        if in_edges:
            in_lines = ["Được gọi từ service khác:"]
            for edge in in_edges[:8]:
                peer = nodes_by_id.get(edge.source)
                peer_label = peer.label if peer else edge.source
                in_lines.append(f"← {peer_label}:")
                ixs = getattr(edge, "interactions", None) or []
                for ix in ixs[:3]:
                    in_lines.append(f"  • {ix.summary}")
                if len(ixs) > 3:
                    in_lines.append(f"  • … và {len(ixs) - 3} lời gọi khác")
            paragraphs.append("\n".join(in_lines))

        full_text = "\n\n".join(paragraphs)
        # Archify component explanation schema enforces maxLength=1200.
        if len(full_text) > 1180:
            trimmed = full_text[:1135]
            cut = trimmed.rfind("\n")
            if cut > 600:
                trimmed = trimmed[:cut]
            full_text = trimmed.rstrip() + "\n… (xem đầy đủ ở bảng chi tiết bên phải)"
        return full_text

    candidate = {
        "schema_version": 1,
        "diagram_type": "architecture",
        "meta": {
            "title": document.title,
            "subtitle": selected.label,
            "output": "architecture.html",
            "quality_profile": "standard",
            "animation": "none",
            "feedback_links": False,
        },
        "layout": {"mode": "auto"},
        "components": [
            {
                "id": n.id,
                "label": n.label,
                "explanation": _build_static_node_explanation(n),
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
                "variant": _edge_variant(e),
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
    candidate["meta"]["subtitle"] = selected.label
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
        candidate["meta"]["subtitle"] = f"{selected.label} · {model_label}"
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
    return candidate, truncated, links


def native_candidate(document, view="overview", group=None):
    candidate, truncated, _links = _native_candidate_with_links(document, view, group)
    return candidate, truncated


def render_native(document, view="overview", group=None, *, nonce=None):
    return _render_native_cached(document.model_dump_json(), view, group, nonce).copy()


@lru_cache(maxsize=16)
def _render_native_cached(serialized, view, group, nonce=None):
    if not _RENDER_SLOTS.acquire(timeout=20):
        raise ValueError("architecture_render_busy")
    try:
        return _render_native(serialized, view, group, nonce)
    finally:
        _RENDER_SLOTS.release()


def _normalize_svg_markers(html: str) -> str:
    """Fix SVG arrowheads to userSpaceOnUse so thick non-scaling strokes never bloat arrows."""
    return re.sub(
        r'(<marker\b[^>]*\bid="arrowhead[^"]*"[^>]*?)'
        r'\s+markerWidth="10"\s+markerHeight="7"\s+refX="9"\s+refY="3\.5"(\s+orient="auto")>',
        r'\1 viewBox="0 0 10 7" markerUnits="userSpaceOnUse"'
        r' markerWidth="9" markerHeight="6.3" refX="8.2" refY="3.5"\2>',
        html,
    )


def _presentation_svg_css() -> str:
    """High-contrast Sáng (Projector) & Dark SVG stylesheet (no '<' or '>' chars)."""
    font_sans = '-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif'
    return (
        "[data-node-id],[data-edge-from],[data-graph-role='automatic-crossover']{"
        "transition:opacity .2s ease}"
        "@keyframes srFlowDash{to{stroke-dashoffset:-28}}"
        # Crisp larger typography
        "svg text{text-rendering:geometricPrecision}"
        f"svg [data-node-id] text[data-node-label]{{"
        f"font-family:{font_sans}!important;font-size:18.5px!important;"
        f"font-weight:700!important;letter-spacing:-0.015em}}"
        '[data-sr-mode="projector"] [data-node-id] text[data-node-label]{'
        "font-size:19px!important;fill:#090d16!important}"
        '[data-sr-mode="dark-hc"] [data-node-id] text[data-node-label]{'
        "fill:#ffffff!important}"
        f'svg [data-node-id] text[data-detail="context"]{{'
        f"font-family:{font_sans}!important;font-size:13px!important;font-weight:600!important}}"
        '[data-sr-mode="projector"] [data-node-id] text[data-detail="context"]{'
        "fill:#1e293b!important}"
        '[data-sr-mode="dark-hc"] [data-node-id] text[data-detail="context"]{'
        "fill:#cbd5e1!important}"
        f'svg [data-node-id] text[data-detail="fine"]{{'
        f"font-family:{font_sans}!important;font-size:10.5px!important;font-weight:600!important}}"
        # Edge labels with clean halo instead of boxy border masks
        "svg g[data-edge-from] rect.c-mask{"
        "fill:transparent!important;stroke:transparent!important}"
        f"svg g[data-edge-from] text{{"
        f"font-family:{font_sans}!important;font-size:15.5px!important;font-weight:800!important;"
        f"letter-spacing:0.01em;paint-order:stroke fill;stroke-width:4px;stroke-linejoin:round}}"
        '[data-sr-mode="projector"] g[data-edge-from] text{'
        "fill:#0f172a!important;stroke:#dde4ee!important}"
        '[data-sr-mode="dark-hc"] g[data-edge-from] text{'
        "fill:#f8fafc!important;stroke:#0b1120!important}"
        # Legend typography & matching swatch colors
        f"svg [data-legend] text{{"
        f"font-family:{font_sans}!important;font-size:12.5px!important;font-weight:600!important}}"
        "svg [data-legend] rect{stroke-width:1.4px!important}"
        # Non-scaling crisp strokes with sleek arrow thickness
        "svg [data-node-id] rect:not(.c-mask){vector-effect:non-scaling-stroke}"
        "svg path[data-edge-from]{"
        "vector-effect:non-scaling-stroke;stroke-width:1.8px!important;"
        "stroke-linecap:round;stroke-linejoin:round}"
        # Light (Sáng / Projector) calm matte, low-glare 7-hue palette
        '[data-sr-mode="projector"] [data-node-id] rect:not(.c-mask){stroke-width:2.4px!important}'
        '[data-sr-mode="projector"] [data-node-id] rect.c-frontend,'
        '[data-sr-mode="projector"] [data-legend] rect.c-frontend{'
        "fill:#cde0ec!important;stroke:#0369a1!important}"
        '[data-sr-mode="projector"] [data-node-id] rect.c-cloud,'
        '[data-sr-mode="projector"] [data-legend] rect.c-cloud{'
        "fill:#e8dec0!important;stroke:#a16207!important}"
        '[data-sr-mode="projector"] [data-node-id] rect.c-backend,'
        '[data-sr-mode="projector"] [data-legend] rect.c-backend{'
        "fill:#c9e0d2!important;stroke:#15803d!important}"
        '[data-sr-mode="projector"] [data-node-id] rect.c-database,'
        '[data-sr-mode="projector"] [data-legend] rect.c-database{'
        "fill:#d2d8ec!important;stroke:#3730a3!important}"
        '[data-sr-mode="projector"] [data-node-id] rect.c-messagebus,'
        '[data-sr-mode="projector"] [data-legend] rect.c-messagebus{'
        "fill:#e8d0ba!important;stroke:#c2410c!important}"
        '[data-sr-mode="projector"] [data-node-id] rect.c-external,'
        '[data-sr-mode="projector"] [data-legend] rect.c-external{'
        "fill:#ddd1e9!important;stroke:#7e22ce!important}"
        '[data-sr-mode="projector"] [data-node-id] rect.c-security,'
        '[data-sr-mode="projector"] [data-legend] rect.c-security{'
        "fill:#e9cfd5!important;stroke:#be123c!important}"
        '[data-sr-mode="projector"] path[data-edge-from].a-default,'
        '[data-sr-mode="projector"] [data-edge-legend] line.a-default{stroke:#334155!important}'
        '[data-sr-mode="projector"] path[data-edge-from].a-dashed,'
        '[data-sr-mode="projector"] [data-edge-legend] line.a-dashed{stroke:#6d28d9!important}'
        '[data-sr-mode="projector"] path[data-edge-from].a-security,'
        '[data-sr-mode="projector"] [data-edge-legend] line.a-security{stroke:#be123c!important}'
        '[data-sr-mode="projector"] path[data-edge-from].a-emphasis,'
        '[data-sr-mode="projector"] [data-edge-legend] line.a-emphasis{stroke:#15803d!important}'
        '[data-sr-mode="projector"] marker polygon,'
        '[data-sr-mode="projector"] [data-edge-legend] polygon{fill:#334155!important}'
        '[data-sr-mode="projector"] marker polygon.m-dashed,'
        '[data-sr-mode="projector"] [data-edge-legend] polygon.m-dashed{fill:#6d28d9!important}'
        '[data-sr-mode="projector"] marker polygon.m-security,'
        '[data-sr-mode="projector"] [data-edge-legend] polygon.m-security{fill:#be123c!important}'
        '[data-sr-mode="projector"] marker polygon.m-emphasis,'
        '[data-sr-mode="projector"] [data-edge-legend] polygon.m-emphasis{fill:#15803d!important}'
        # Dark high-separation 7-hue palette matching the projector layer colors
        '[data-sr-mode="dark-hc"] [data-node-id] rect:not(.c-mask){stroke-width:2.4px!important}'
        '[data-sr-mode="dark-hc"] [data-node-id] rect.c-frontend,'
        '[data-sr-mode="dark-hc"] [data-legend] rect.c-frontend{'
        "fill:#0c3547!important;stroke:#38bdf8!important}"
        '[data-sr-mode="dark-hc"] [data-node-id] rect.c-cloud,'
        '[data-sr-mode="dark-hc"] [data-legend] rect.c-cloud{'
        "fill:#3b2d0a!important;stroke:#facc15!important}"
        '[data-sr-mode="dark-hc"] [data-node-id] rect.c-backend,'
        '[data-sr-mode="dark-hc"] [data-legend] rect.c-backend{'
        "fill:#0b3624!important;stroke:#34d399!important}"
        '[data-sr-mode="dark-hc"] [data-node-id] rect.c-database,'
        '[data-sr-mode="dark-hc"] [data-legend] rect.c-database{'
        "fill:#1e2252!important;stroke:#818cf8!important}"
        '[data-sr-mode="dark-hc"] [data-node-id] rect.c-messagebus,'
        '[data-sr-mode="dark-hc"] [data-legend] rect.c-messagebus{'
        "fill:#451f0a!important;stroke:#fb923c!important}"
        '[data-sr-mode="dark-hc"] [data-node-id] rect.c-external,'
        '[data-sr-mode="dark-hc"] [data-legend] rect.c-external{'
        "fill:#2f164a!important;stroke:#c084fc!important}"
        '[data-sr-mode="dark-hc"] [data-node-id] rect.c-security,'
        '[data-sr-mode="dark-hc"] [data-legend] rect.c-security{'
        "fill:#451123!important;stroke:#fb7185!important}"
        '[data-sr-mode="dark-hc"] path[data-edge-from].a-default,'
        '[data-sr-mode="dark-hc"] [data-edge-legend] line.a-default{stroke:#cbd5e1!important}'
        '[data-sr-mode="dark-hc"] path[data-edge-from].a-dashed,'
        '[data-sr-mode="dark-hc"] [data-edge-legend] line.a-dashed{stroke:#c4b5fd!important}'
        '[data-sr-mode="dark-hc"] marker polygon,'
        '[data-sr-mode="dark-hc"] [data-edge-legend] polygon{fill:#cbd5e1!important}'
        '[data-sr-mode="dark-hc"] [data-edge-legend] polygon.m-dashed{fill:#c4b5fd!important}'
        # Compact Labels mode (Gọn nhãn)
        '[data-sr-compact="true"] [data-node-id] text[data-detail="context"],'
        '[data-sr-compact="true"] [data-node-id] text[data-detail="fine"]{'
        "opacity:0!important}"
        '[data-sr-compact="true"] [data-node-id] text[data-node-label]{'
        "font-size:21px!important;transform:translateY(10px)}"
        '[data-sr-compact="true"]:not([data-sr-flow="true"]) '
        'g[data-edge-from]:not([data-sr-highlight="1"]) text{opacity:0!important}'
        # Flow-only mode (Đường đi): ghost node boxes so ONLY routes & protocol labels stand out
        '[data-sr-flow="true"] [data-node-id]{opacity:.22!important}'
        '[data-sr-flow="true"] [data-node-id] rect:not(.c-mask),'
        '[data-sr-flow="true"] [data-node-id] rect.c-mask{'
        "fill:transparent!important;stroke-dasharray:4 4!important;stroke-width:1.2px!important}"
        '[data-sr-flow="true"] [data-node-id] text[data-detail="context"],'
        '[data-sr-flow="true"] [data-node-id] text[data-detail="fine"],'
        '[data-sr-flow="true"] [data-node-id] path,'
        '[data-sr-flow="true"] [data-node-id] circle{opacity:0!important}'
        '[data-sr-flow="true"] [data-node-id] text[data-node-label]{'
        "font-size:14px!important;transform:translateY(8px)}"
        '[data-sr-flow="true"] path[data-edge-from]{'
        "stroke:#0f766e!important;stroke-width:2.3px!important}"
        '[data-sr-flow="true"] path[data-edge-from].a-dashed{'
        "stroke:#7c3aed!important;animation:srFlowDash .85s linear infinite!important}"
        '[data-sr-mode="dark-hc"][data-sr-flow="true"] path[data-edge-from]{'
        "stroke:#38bdf8!important}"
        '[data-sr-mode="dark-hc"][data-sr-flow="true"] path[data-edge-from].a-dashed{'
        "stroke:#c084fc!important}"
        '[data-sr-flow="true"] marker polygon{fill:#0f766e!important}'
        '[data-sr-mode="dark-hc"][data-sr-flow="true"] marker polygon{fill:#38bdf8!important}'
        '[data-sr-flow="true"] g[data-edge-from] text{'
        "opacity:1!important;font-weight:700!important}"
        # Spotlight (hover/click) & Region Filter (Gateway & Service / Tầng Data)
        '[data-sr-focus="true"] [data-sr-dim="1"]{opacity:.07!important}'
        '[data-sr-region-filter="true"] [data-sr-dim="1"]{opacity:.10!important}'
        '[data-sr-focus="true"] [data-sr-selected="1"]{opacity:1!important}'
        '[data-sr-focus="true"] [data-sr-selected="1"] rect:not(.c-mask){'
        "stroke-width:3px!important}"
        '[data-sr-focus="true"] path[data-sr-highlight="1"]{'
        "opacity:1!important;stroke:#0f766e!important;stroke-width:2.5px!important}"
        '[data-sr-focus="true"] path[data-sr-highlight="1"].a-dashed{'
        "stroke:#7c3aed!important;animation:srFlowDash .85s linear infinite!important}"
        '[data-sr-mode="dark-hc"][data-sr-focus="true"] path[data-sr-highlight="1"]{'
        "stroke:#2dd4bf!important}"
        '[data-sr-mode="dark-hc"][data-sr-focus="true"] path[data-sr-highlight="1"].a-dashed{'
        "stroke:#c084fc!important}"
        '[data-sr-focus="true"] g[data-sr-highlight="1"] text{'
        "opacity:1!important;font-weight:700!important}"
        # Keep Live comets flowing cleanly on focused node edges (in -> out) & hide dimmed ones
        "@keyframes srFocusComet{"
        "0%{stroke-dashoffset:calc(var(--flow-len,0px) + var(--flow-shift,0px));opacity:0}"
        "6%{opacity:var(--flow-peak,0.95)}"
        "44%{stroke-dashoffset:var(--flow-shift,0px);opacity:var(--flow-peak,0.95)}"
        "52%,100%{stroke-dashoffset:var(--flow-shift,0px);opacity:0}}"
        "@keyframes srFocusRipple{"
        "0%{r:2px;opacity:var(--flow-peak,0.75)}"
        "28%,100%{r:18px;opacity:0}}"
        '[data-sr-focus="true"] .ambient-edge-flow[data-sr-dim="1"],'
        '[data-sr-region-filter="true"] .ambient-edge-flow[data-sr-dim="1"]{'
        "display:none!important;opacity:0!important}"
        '[data-sr-focus="true"] .ambient-flow-wake[data-sr-highlight="1"]{'
        "display:none!important}"
        'html[data-motion="live"] [data-sr-focus="true"] '
        '.ambient-edge-flow[data-sr-highlight="1"]:not(.ambient-flow-wake):not(.ambient-flow-ripple){'
        "display:inline!important;animation-name:srFocusComet!important;"
        "animation-duration:2.4s!important;animation-timing-function:linear!important;"
        "animation-iteration-count:infinite!important;animation-fill-mode:backwards!important}"
        'html[data-motion="live"] [data-sr-focus="true"] '
        '.ambient-edge-flow[data-sr-highlight="1"][data-sr-focus-role="in"]{'
        "animation-delay:0s!important}"
        'html[data-motion="live"] [data-sr-focus="true"] '
        '.ambient-edge-flow[data-sr-highlight="1"][data-sr-focus-role="out"]{'
        "animation-delay:1.15s!important}"
        'html[data-motion="live"] [data-sr-focus="true"] '
        '.ambient-flow-ripple[data-sr-highlight="1"]{'
        "display:inline!important;animation-name:srFocusRipple!important;"
        "animation-duration:2.4s!important;animation-timing-function:linear!important;"
        "animation-iteration-count:infinite!important;animation-fill-mode:backwards!important}"
        'html[data-motion="live"] [data-sr-focus="true"] '
        '.ambient-flow-ripple[data-sr-highlight="1"][data-sr-focus-role="in"]{'
        "animation-delay:1.05s!important}"
        'html[data-motion="live"] [data-sr-focus="true"] '
        '.ambient-flow-ripple[data-sr-highlight="1"][data-sr-focus-role="out"]{'
        "animation-delay:2.2s!important}"
    )


def _presentation_page_css() -> str:
    """HTML wrapper overrides for Projector Mode and full-bleed fullscreen stage."""
    return (
        'html[data-sr-mode="projector"],html[data-sr-mode="projector"] body{'
        "--bg:#dde4ee;--panel:#e8eef6;--panel-border:#b7c4d4;--mask:#dde4ee;"
        "--grid:#b7c4d4;--canvas-dot:#b7c4d4;--text:#0f172a;--text-muted:#334155;"
        "background:#dde4ee!important;color:#0f172a!important}"
        'html[data-sr-mode="dark-hc"],html[data-sr-mode="dark-hc"] body{'
        "--bg:#0b1120;--panel:#0f172a;--panel-border:#334155;--mask:#0b1120;"
        "--grid:#1e293b;--canvas-dot:rgba(148,163,184,0.16);--text:#ffffff;--text-muted:#cbd5e1;"
        "background:#0b1120!important;color:#ffffff!important}"
        'html[data-sr-mode="projector"] .diagram-container{'
        "background-color:#dde4ee!important;"
        "background-image:radial-gradient(#b7c4d4 1.15px,transparent 1.15px)!important;"
        "background-size:24px 24px!important}"
        'html[data-sr-mode="dark-hc"] .diagram-container{'
        "background-color:#0b1120!important;"
        "background-image:radial-gradient(rgba(148,163,184,0.16) 1.15px,"
        "transparent 1.15px)!important;"
        "background-size:24px 24px!important}"
        'html[data-sr-mode="projector"] svg rect[fill="url(#grid)"],'
        'html[data-sr-mode="dark-hc"] svg rect[fill="url(#grid)"]{opacity:0!important}'
        # Fullscreen stage: reclaim 100vw x 100vh and hide overlapping Archify chrome
        'html[data-sr-stage="true"],html[data-sr-stage="true"] body{'
        "width:100vw!important;height:100vh!important;margin:0!important;padding:0!important;"
        "overflow:hidden!important}"
        'html[data-sr-stage="true"] .header,html[data-sr-stage="true"] .toolbar,'
        'html[data-sr-stage="true"] .diagram-nav,html[data-sr-stage="true"] .cards,'
        'html[data-sr-stage="true"] .overview-map,'
        'html[data-sr-stage="true"] .node-finder{display:none!important}'
        'html[data-sr-stage="true"] .container{'
        "width:100vw!important;max-width:none!important;height:100vh!important;"
        "margin:0!important;padding:0!important}"
        'html[data-sr-stage="true"] .diagram-container{'
        "width:100vw!important;height:100vh!important;min-height:100vh!important;"
        "margin:0!important;padding:0!important;border:0!important;border-radius:0!important;"
        "box-shadow:none!important;cursor:grab;overflow:hidden!important}"
        'html[data-sr-stage="true"] .diagram-container:active{cursor:grabbing}'
        'html[data-sr-stage="true"] .diagram-container svg{'
        "width:100%!important;height:100%!important;max-width:none!important;"
        "max-height:none!important;display:block!important}"
        # Compact Semantic Passport card (slim width + tight density + no node overlap)
        ".focus-chip{"
        "width:clamp(205px,23vw,252px)!important;max-width:calc(100% - 24px)!important;"
        "border-radius:0.75rem!important;font-size:0.65rem!important}"
        ".relationship-lens-head{"
        "gap:0.45rem!important;padding:0.62rem 0.6rem 0.48rem!important}"
        ".relationship-lens-title{font-size:0.74rem!important;line-height:1.25!important}"
        ".semantic-passport-detail{font-size:0.59rem!important;line-height:1.3!important}"
        ".semantic-passport-badges{gap:0.22rem!important;margin-top:0.3rem!important}"
        ".semantic-passport-badges span{"
        "padding:0.1rem 0.34rem!important;font-size:0.54rem!important}"
        ".semantic-passport-id{display:none!important}"
        "#btn-focus-copy,"
        '.semantic-passport-meta [data-passport="context"],'
        '.semantic-passport-meta [data-passport="tag"],'
        '.semantic-passport-meta [data-passport="id"],'
        ".semantic-passport-reach{display:none!important}"
        ".sr-exp-src{display:flex;align-items:center;justify-content:space-between;gap:8px;"
        "min-width:0;box-sizing:border-box;width:100%;"
        "padding:7px 10px;border-radius:8px;background:rgba(148,163,184,0.12);margin-bottom:8px;"
        "font-size:0.66rem;color:var(--text-muted)}"
        ".sr-exp-src code{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;"
        "white-space:nowrap;color:var(--text);font-size:0.66rem;"
        "font-family:ui-monospace,SFMono-Regular,Menlo,monospace}"
        ".sr-exp-sec{margin-top:8px;min-width:0}"
        ".sr-exp-sec-title{font-size:0.62rem;font-weight:800;letter-spacing:0.08em;"
        "text-transform:uppercase;color:var(--frontend-stroke);margin-bottom:6px}"
        ".sr-exp-item{display:grid;grid-template-columns:minmax(0,1fr);gap:6px;min-width:0;"
        "box-sizing:border-box;width:100%;padding:9px 10px;margin-bottom:7px;border-radius:9px;"
        "border:1px solid var(--toolbar-border);background:rgba(15,23,42,0.28)}"
        'html[data-sr-mode="projector"] .sr-exp-item{background:rgba(241,245,249,0.9)}'
        ".sr-exp-top{display:flex;align-items:center;justify-content:space-between;gap:8px;"
        "min-width:0}"
        ".sr-exp-top strong{flex:1;min-width:0;font-size:0.72rem;color:var(--text);"
        "overflow:hidden;text-overflow:ellipsis;white-space:nowrap}"
        ".sr-exp-badge{flex:none;padding:2px 8px;border-radius:999px;font-size:0.58rem;"
        "font-weight:700;border:1px solid var(--frontend-stroke);color:var(--frontend-stroke)}"
        ".sr-exp-desc{margin:0;font-size:0.65rem;line-height:1.45;color:var(--text);"
        "white-space:pre-line;overflow-wrap:anywhere;min-width:0}"
        ".sr-exp-bot{display:flex;align-items:center;justify-content:space-between;gap:8px;"
        "min-width:0;padding-top:2px;font-size:0.61rem;color:var(--text-muted)}"
        ".sr-exp-file{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;"
        "white-space:nowrap;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;"
        "color:var(--text-muted)}"
        ".sr-exp-gh{flex:none;padding:3px 9px!important;border-radius:6px!important;"
        "border:1px solid var(--frontend-stroke)!important;color:var(--frontend-stroke)!important;"
        "background:transparent!important;font-size:0.6rem!important;font-weight:700!important;"
        "cursor:pointer!important}"
        ".sr-exp-gh:hover{background:var(--toolbar-hover)!important}"
        ".sr-exp-role{margin:0 0 8px;padding:7px 10px;border-radius:8px;"
        "background:rgba(56,189,248,0.08);border-left:2.5px solid var(--frontend-stroke);"
        "font-size:0.65rem;line-height:1.45;color:var(--text);min-width:0;overflow-wrap:anywhere}"
        'html[data-sr-mode="projector"] .sr-exp-role{background:rgba(2,132,199,0.07)}'
        '#focus-chip[data-explaining="true"]{'
        "width:clamp(320px,38vw,440px)!important;max-width:calc(100% - 24px)!important;"
        "height:auto!important;top:12px!important;bottom:auto!important;"
        "max-height:calc(100% - 24px)!important;display:flex!important;"
        "flex-direction:column!important}"
        'html[data-sr-stage="true"] .focus-chip,'
        'html[data-sr-stage="true"] #focus-chip[data-explaining="true"]{'
        "top:58px!important;max-height:calc(100% - 76px)!important}"
        '#focus-chip[data-explaining="true"] .relationship-lens-head,'
        '#focus-chip[data-explaining="true"] .relationship-lens-list,'
        '#focus-chip[data-explaining="true"] .semantic-passport-reach,'
        '#focus-chip[data-explaining="true"] .semantic-passport-drilldowns{'
        "display:none!important}"
        '#focus-chip[data-explaining="true"] .semantic-passport-explanation{'
        "position:static!important;inset:auto!important;display:flex!important;"
        "flex-direction:column!important;flex:1 1 auto!important;min-height:0!important;"
        "max-height:calc(100vh - 36px)!important}"
        "#focus-explanation-body{display:grid!important;"
        "grid-template-columns:minmax(0,1fr)!important;align-content:start!important;"
        "flex:1 1 auto!important;min-height:0!important;"
        "max-height:min(60vh,460px)!important;overflow-y:auto!important;"
        "overflow-x:hidden!important;padding-right:4px!important}"
        ".relationship-lens-list{"
        "max-height:min(12.5rem,36vh)!important;padding:0.28rem!important}"
        ".relationship-lens-group-title{padding:0.18rem 0.3rem 0.1rem!important}"
        ".relationship-lens-row{padding:0.28rem 0.38rem!important;gap:0.04rem 0.35rem!important}"
        ".relationship-lens-row strong{font-size:0.64rem!important}"
        ".relationship-lens-row small{font-size:0.53rem!important}"
        # Hide unused Visual Identity preset dropdown (locked to high-contrast palette)
        ".preset-wrap,#btn-preset,#preset-menu{display:none!important}"
        # Hide broken Copy link actions & keep explanation prose cleanly wrapped
        "#btn-focus-copy,#route-probe-copy{display:none!important}"
        ".semantic-passport-explanation-body p.sr-exp-desc{"
        "white-space:pre-line!important;line-height:1.45!important;"
        "font-size:0.65rem!important;margin:0!important}"
    )


def _short_edge_why(proto: str, kind: str, target_cat: str) -> str:
    low = (proto or "").casefold()
    if "proxy" in low:
        return "Chuyển tiếp HTTP"
    if "rest" in low:
        return "Gọi dịch vụ ngoài" if target_cat == "external" else "Gọi API đồng bộ"
    if low in {"http", "https"}:
        return "Truy cập giao diện web"
    if "grpc" in low:
        return "Gọi RPC đồng bộ"
    if "sql" in low or "mongo" in low or "dynamo" in low:
        return "Đọc/ghi cơ sở dữ liệu"
    if "redis" in low:
        return "Đọc/ghi bộ nhớ đệm"
    if "sub" in low:
        return "Nhận sự kiện bất đồng bộ"
    if "pub" in low or "amqp" in low or "kafka" in low or kind == "message":
        return "Phát sự kiện bất đồng bộ"
    if kind == "storage":
        return "Đọc/ghi dữ liệu"
    return "Kết nối dịch vụ"


def _is_compose_path(path: str) -> bool:
    low = Path(path).name.casefold()
    return "compose" in low and low.endswith((".yml", ".yaml"))


def _pick_best_edge_evidence(rel, proofs: dict) -> tuple[str, int]:
    """Prefer verified call-site source/proxy lines over generic Compose depends_on lines."""
    if rel is None:
        return "", 1
    ixs = getattr(rel, "interactions", None) or []
    for ix in ixs:
        sp = getattr(ix, "source_path", "") or ""
        if sp and not _is_compose_path(sp):
            return sp, int(getattr(ix, "line", 1) or 1)
    ev_list = [proofs[eid] for eid in (rel.evidence_ids or []) if eid in proofs]
    non_compose = next((ev for ev in ev_list if ev.path and not _is_compose_path(ev.path)), None)
    chosen = non_compose or (ev_list[0] if ev_list else None)
    if chosen and chosen.path:
        return chosen.path, int(chosen.line_start or 1)
    for ix in ixs:
        sp = getattr(ix, "source_path", "") or ""
        if sp:
            return sp, int(getattr(ix, "line", 1) or 1)
    return "", 1


def _format_single_interaction(text: str, *, src_label: str, tgt_label: str, direction: str) -> str:
    low = text.casefold()
    if low.startswith("đọc/ghi bảng:"):
        tables = text.split(":", 1)[1].strip()
        if direction == "out":
            return f"Truy vấn & lưu dữ liệu bảng {tables} trên {tgt_label} qua SQL."
        return f"{src_label} truy vấn & lưu trực tiếp bảng {tables} qua SQL."
    if low.startswith("chuyển tiếp api "):
        if direction == "in":
            route = text[len("chuyển tiếp api ") :].split(" tới ", 1)[0].strip()
            return f"Nhận yêu cầu {route} do {src_label} chuyển tiếp vào."
        return text if text.endswith(".") else text + "."
    if low.startswith("phát sự kiện:"):
        ev = text.split(":", 1)[1].strip()
        if direction == "out":
            return f"Phát sự kiện bất đồng bộ ({ev}) lên {tgt_label}."
        return f"Nhận sự kiện ({ev}) do {src_label} phát lên hàng đợi."
    if low.startswith(("nhận sự kiện:", "lắng nghe", "tiêu thụ sự kiện:")):
        if direction == "in":
            return f"Nhận sự kiện bất đồng bộ từ {src_label} ({text})."
        return f"Đẩy sự kiện bất đồng bộ sang {tgt_label} ({text})."
    if "cache" in low or "redis" in low:
        if direction == "out":
            return f"{text} trên {tgt_label}." if tgt_label.casefold() not in low else text
        return f"{src_label} {text[0].lower() + text[1:]}."
    if direction == "in" and not low.startswith(src_label.casefold()):
        return f"{src_label} gọi {text}."
    return text if text.endswith(".") else text + "."


def _edge_explain_summary(
    rel,
    proto: str,
    kind: str,
    tgt_cat: str,
    *,
    src_label: str,
    tgt_label: str,
    direction: str,
) -> str:
    """Build concise, concrete directional explanation for a single relationship card."""
    ixs = getattr(rel, "interactions", None) or [] if rel is not None else []
    summaries = [
        (getattr(ix, "summary", "") or "").strip()
        for ix in ixs
        if (getattr(ix, "summary", "") or "").strip()
    ]
    if summaries:
        if len(summaries) == 1:
            return _format_single_interaction(
                summaries[0], src_label=src_label, tgt_label=tgt_label, direction=direction
            )
        shown = [f"• {s}" for s in summaries[:3]]
        if len(summaries) > 3:
            shown.append(f"• … và {len(summaries) - 3} lời gọi khác")
        return "\n".join(shown)
    low = (proto or "").casefold()
    if "proxy" in low:
        if direction == "out":
            return f"Reverse proxy chuyển tiếp lưu lượng HTTP sang {tgt_label}."
        return f"Nhận lưu lượng HTTP do {src_label} chuyển tiếp vào."
    if low in {"http", "https"}:
        if direction == "out":
            return f"Gửi yêu cầu {proto} từ giao diện người dùng qua {tgt_label}."
        return f"Tiếp nhận lưu lượng {proto} từ giao diện {src_label}."
    if tgt_cat == "external":
        if direction == "out":
            return f"Gọi API dịch vụ bên ngoài {tgt_label} qua {proto or 'HTTPS/REST'}."
        return f"Được {src_label} gọi tích hợp qua {proto or 'HTTPS/REST'}."
    if "sql" in low or "mongo" in low or "dynamo" in low or kind == "storage":
        if "redis" in low:
            return (
                f"Đọc/ghi dữ liệu bộ nhớ đệm trên {tgt_label}."
                if direction == "out"
                else f"Lưu trữ bộ nhớ đệm cho {src_label}."
            )
        return (
            f"Truy vấn & lưu trữ dữ liệu trên {tgt_label} qua {proto or 'SQL'}."
            if direction == "out"
            else f"{src_label} đọc/ghi dữ liệu trực tiếp qua {proto or 'SQL'}."
        )
    if "sub" in low:
        return (
            f"Đẩy sự kiện bất đồng bộ sang {tgt_label} xử lý nền."
            if direction == "out"
            else f"Lắng nghe & xử lý sự kiện bất đồng bộ từ {src_label}."
        )
    if "pub" in low or "amqp" in low or "kafka" in low or kind == "message":
        return (
            f"Phát sự kiện bất đồng bộ vào hàng đợi {tgt_label}."
            if direction == "out"
            else f"Nhận sự kiện bất đồng bộ do {src_label} phát lên."
        )
    if "rest" in low or "grpc" in low or kind == "request":
        if direction == "out":
            return f"Gọi API đồng bộ sang {tgt_label} qua {proto or 'HTTP/REST'}."
        return f"Nhận yêu cầu API đồng bộ từ {src_label} qua {proto or 'HTTP/REST'}."
    return _short_edge_why(proto, kind, tgt_cat)


def _join_peers(items: list[dict], limit: int = 3) -> str:
    names = [it["peer"] for it in items if it.get("peer")]
    if not names:
        return ""
    if len(names) <= limit:
        return ", ".join(names)
    return ", ".join(names[:limit]) + f" và {len(names) - limit} khối khác"


def _build_node_summary(comp, out_items: list[dict], in_items: list[dict]) -> str:
    """Build a crisp 1–2 sentence Vietnamese summary of what this component does."""
    if comp is None:
        return ""
    cat = comp.category
    tech = (comp.technology or "").strip()
    tech_tag = f" ({tech})" if tech and tech != comp.label else ""
    in_names = _join_peers(in_items)
    out_names = _join_peers(out_items)

    if cat == "frontend":
        via = f" — gửi yêu cầu người dùng tới {out_names}" if out_names else ""
        return f"Ứng dụng giao diện web{tech_tag}{via}."
    if cat == "infrastructure":
        parts = []
        if in_names:
            parts.append(f"nhận lưu lượng từ {in_names}")
        if out_names:
            parts.append(f"chuyển tiếp vào {out_names}")
        tail = " — " + " và ".join(parts) if parts else ""
        return f"Cổng điều phối / Reverse Proxy{tech_tag}{tail}."
    if cat == "database":
        is_cache = "redis" in tech.casefold() or "cache" in tech.casefold()
        kind_label = (
            f"Bộ nhớ đệm {tech or 'Cache'}" if is_cache else f"Cơ sở dữ liệu {tech or 'DB'}"
        )
        tail = f" — lưu trữ dữ liệu cho {in_names}" if in_names else ""
        return f"{kind_label}{tail}."
    if cat == "messaging":
        parts = []
        if in_names:
            parts.append(f"nhận sự kiện từ {in_names}")
        if out_names:
            parts.append(f"chuyển tới {out_names}")
        tail = " — " + " và ".join(parts) if parts else ""
        return f"Hàng đợi sự kiện {tech or comp.label}{tail}."
    if cat == "external":
        tail = f" — được {in_names} gọi tích hợp từ bên ngoài" if in_names else ""
        return f"Dịch vụ bên thứ ba{tech_tag}{tail}."

    # Backend / Worker service
    if "gateway" in comp.label.casefold():
        tail = (
            f" — điều phối yêu cầu từ {in_names or 'client'} sang {len(out_items)} service nội bộ"
        )
        return f"Cổng API trung tâm{tech_tag}{tail}."
    details: list[str] = []
    eps = list(getattr(comp, "exposed_endpoints", None) or [])
    if eps:
        preview = ", ".join(eps[:2])
        more = f" (+{len(eps) - 2})" if len(eps) > 2 else ""
        details.append(f"mở API {preview}{more}")
    if out_names:
        details.append(f"kết nối tới {out_names}")
    if in_names and not details:
        details.append(f"nhận yêu cầu từ {in_names}")
    tail = " — " + "; ".join(details) if details else ""
    return f"Service xử lý{tech_tag}{tail}."


def _build_explain_map(document, candidate: dict, merged_links=None) -> dict[str, dict]:
    """Build concise, evidence-linked explanation payloads for each rendered node."""
    proofs = {p.id: p for p in document.evidence}
    comps_by_id = {c.id: c for c in document.components}
    source_rels = list(merged_links) if merged_links is not None else list(document.relationships)
    rels_by_id = {r.id: r for r in source_rels}
    rels_by_pair = {(r.source, r.target): r for r in source_rels}
    cand_labels = {c["id"]: c["label"] for c in candidate.get("components", [])}
    out_map: dict[str, list[dict]] = {cid: [] for cid in cand_labels}
    in_map: dict[str, list[dict]] = {cid: [] for cid in cand_labels}

    for conn in candidate.get("connections", []):
        src_id, tgt_id = conn.get("from", ""), conn.get("to", "")
        if src_id not in cand_labels or tgt_id not in cand_labels:
            continue
        rel = rels_by_id.get(conn.get("id", "")) or rels_by_pair.get((src_id, tgt_id))
        if rel is None:
            rel = next(
                (r for r in document.relationships if r.source == src_id and r.target == tgt_id),
                None,
            )
        proto = conn.get("label") or (rel.protocol if rel else "") or ""
        kind = rel.kind if rel else "request"
        tgt_cat = comps_by_id[tgt_id].category if tgt_id in comps_by_id else ""
        ev_path, ev_line = _pick_best_edge_evidence(rel, proofs)
        src_lbl, tgt_lbl = cand_labels[src_id], cand_labels[tgt_id]
        why_out = _edge_explain_summary(
            rel, proto, kind, tgt_cat, src_label=src_lbl, tgt_label=tgt_lbl, direction="out"
        )
        why_in = _edge_explain_summary(
            rel, proto, kind, tgt_cat, src_label=src_lbl, tgt_label=tgt_lbl, direction="in"
        )
        out_map[src_id].append(
            {
                "peer": tgt_lbl,
                "proto": proto,
                "why": why_out,
                "path": ev_path,
                "line": ev_line,
            }
        )
        in_map[tgt_id].append(
            {
                "peer": src_lbl,
                "proto": proto,
                "why": why_in,
                "path": ev_path,
                "line": ev_line,
            }
        )

    payload: dict[str, dict] = {}
    for comp in candidate.get("components", []):
        cid = comp["id"]
        doc_comp = comps_by_id.get(cid)
        ev_list = [
            proofs[eid] for eid in (doc_comp.evidence_ids if doc_comp else []) if eid in proofs
        ]
        ev0 = next((ev for ev in ev_list if ev.path and not _is_compose_path(ev.path)), None) or (
            ev_list[0] if ev_list else None
        )
        outs = out_map.get(cid, [])
        ins = in_map.get(cid, [])
        payload[cid] = {
            "title": comp["label"],
            "summary": _build_node_summary(doc_comp, outs, ins),
            "src": {"path": ev0.path, "line": ev0.line_start} if ev0 else None,
            "out": outs,
            "in": ins,
        }
    return payload


def _render_native(serialized, view, group, nonce=None):
    from smartregression.contracts.architecture_system import SystemDocument

    document = SystemDocument.model_validate_json(serialized)
    candidate, truncated, rendered_links = _native_candidate_with_links(document, view, group)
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
        css = [
            _presentation_svg_css(),
            ".header{flex-wrap:wrap!important;row-gap:10px!important}",
            ".header-row{min-width:220px!important;flex:1 1 220px!important}",
            ".toolbar{flex-wrap:wrap!important;max-width:100%!important}",
        ]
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

        def _heal_label_collisions(
            cand: dict, failure_output: bytes, *, selective_drop: bool = False
        ) -> bool:
            """Parse Archify label overlap diagnostics and relocate or selectively clear ONLY
            the colliding edge label(s) so all other protocol labels remain visible."""
            try:
                payload = json.loads(failure_output.decode("utf-8", "replace"))
            except ValueError:
                return False
            messages: list[str] = []
            for diag in payload.get("diagnostics") or []:
                msg = diag.get("message")
                if isinstance(msg, str):
                    messages.append(msg)
            if not messages and isinstance(payload.get("error"), str):
                messages.append(payload["error"])
            if not messages:
                return False

            comp_centers: dict[str, tuple[float, float]] = {}
            for comp in cand.get("components") or []:
                pos = comp.get("pos")
                size = comp.get("size") or [264, 86]
                if isinstance(pos, list) and len(pos) == 2:
                    comp_centers[comp["id"]] = (
                        float(pos[0]) + float(size[0]) / 2.0,
                        float(pos[1]) + float(size[1]) / 2.0,
                    )

            changed = False
            pat = re.compile(
                r'Label\s+"([^"]+)"\s+overlaps\s+(?:component\s+"([^"]+)"|label\s+"([^"]+)")'
                r"[\s\S]*?label rect:\s*\[(\d+),\s*(\d+),\s*(\d+),\s*(\d+)\]"
                r"(?:[\s\S]*?Suggested fix:\s*set labelAt \[(\d+),\s*(\d+)\])?",
            )
            for msg in messages:
                for match in pat.finditer(msg):
                    lbl = match.group(1)
                    overlap_comp = match.group(2)
                    lx, ly, lw, lh = (int(match.group(i)) for i in (4, 5, 6, 7))
                    cx, cy = lx + lw / 2.0, ly + lh / 2.0
                    sx = int(match.group(8)) if match.group(8) else None
                    sy = int(match.group(9)) if match.group(9) else None

                    candidates = [
                        c for c in cand.get("connections") or [] if (c.get("label") or "") == lbl
                    ]
                    if not candidates:
                        continue

                    def _dist(
                        conn: dict,
                        _cx: float = cx,
                        _cy: float = cy,
                        _ov: str | None = overlap_comp,
                    ) -> float:
                        p1 = comp_centers.get(conn.get("from", ""))
                        p2 = comp_centers.get(conn.get("to", ""))
                        if not p1 or not p2:
                            return 1e9
                        mx, my = (p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0
                        bonus = -200.0 if _ov and _ov in {conn.get("from"), conn.get("to")} else 0.0
                        return ((mx - _cx) ** 2 + (my - _cy) ** 2) ** 0.5 + bonus

                    target_conn = min(candidates, key=_dist)
                    if not selective_drop and sx is not None and sy is not None:
                        if target_conn.get("labelAt") != [sx, sy]:
                            target_conn["labelAt"] = [sx, sy]
                            changed = True
                            continue
                    if target_conn.get("label"):
                        target_conn["label"] = ""
                        target_conn.pop("labelAt", None)
                        changed = True
            return changed

        def _run_with_label_heal(cand: dict, timeout: float) -> bytes:
            attempt = json.loads(json.dumps(cand))
            for step in range(3):
                try:
                    return run_renderer(attempt, timeout=timeout)
                except CommandFailure as exc:
                    healed = _heal_label_collisions(attempt, exc.output, selective_drop=(step >= 1))
                    if not healed:
                        raise
            return run_renderer(attempt, timeout=timeout)

        def _try_variants(base_cand):
            # Fast bounded attempts that preserve 100% of edges + protocol labels first,
            # auto-healing colliding labels via Archify diagnostics before ever dropping labels.
            variants: list[tuple[dict, float, bool]] = [(base_cand, 20, True)]

            # Variant 2: Wider layered horizontal layout (gives edge labels generous breathing room)
            wide_labeled = json.loads(json.dumps(base_cand))
            wide_labeled["meta"]["quality_profile"] = "standard"
            wide_labeled["boundaries"] = []
            _hierarchical_layout(
                wide_labeled["components"],
                wide_labeled["connections"],
                {n.id: n.category for n in document.components},
                x_step=400,
                y_step=260,
            )
            variants.append((wide_labeled, 18, True))

            # Variant 3: Extra-spacious layered layout with fast profile + label heal
            spacious_labeled = json.loads(json.dumps(base_cand))
            spacious_labeled["meta"]["quality_profile"] = "fast"
            spacious_labeled["boundaries"] = []
            _hierarchical_layout(
                spacious_labeled["components"],
                spacious_labeled["connections"],
                {n.id: n.category for n in document.components},
                x_step=460,
                y_step=340,
            )
            variants.append((spacious_labeled, 14, True))

            # Variant 4: Archify auto layout WITH all protocol labels preserved
            auto_labeled = json.loads(json.dumps(base_cand))
            auto_labeled["meta"]["quality_profile"] = "standard"
            auto_labeled["boundaries"] = []
            for comp in auto_labeled["components"]:
                comp.pop("pos", None)
                comp.pop("size", None)
            variants.append((auto_labeled, 14, False))

            # Variant 5: Wide layered layout unlabeled (only if every labeled heal attempt fails)
            unlabeled_layered = json.loads(json.dumps(wide_labeled))
            for conn in unlabeled_layered["connections"]:
                conn["label"] = ""
            variants.append((unlabeled_layered, 12, False))

            # Unlabeled / trimmed fallbacks only as absolute last resort for dense stress graphs.
            compact = json.loads(json.dumps(auto_labeled))
            for conn in compact["connections"]:
                conn["label"] = ""
            variants.append((compact, 10, False))
            if len(compact["connections"]) > 12:
                trimmed_compact = json.loads(json.dumps(compact))
                trimmed_compact["connections"] = trimmed_compact["connections"][:12]
                variants.append((trimmed_compact, 10, False))

            last_err = None
            for attempt, timeout, allow_heal in variants:
                try:
                    if allow_heal:
                        return _run_with_label_heal(attempt, timeout=timeout)
                    return run_renderer(attempt, timeout=timeout)
                except (CommandFailure, subprocess.TimeoutExpired) as exc:
                    last_err = exc
            assert last_err is not None
            raise last_err

        raw = _try_variants(candidate)
        html = raw.decode("utf-8").replace("\r\n", "\n")
    html = localize_controls(html)
    html = _relabel_svg_legend(html)
    html = _normalize_svg_markers(html)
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
    css = [
        _presentation_svg_css(),
        _presentation_page_css(),
        ".header{flex-wrap:wrap!important;row-gap:10px!important}",
        ".header-row{min-width:220px!important;flex:1 1 220px!important}",
        ".toolbar{flex-wrap:wrap!important;max-width:100%!important}",
    ]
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
    nonce = nonce or secrets.token_hex(16)
    explain_map = _build_explain_map(document, candidate, merged_links=rendered_links)
    explain_json = (
        json.dumps(explain_map, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    bridge = """(()=>{'use strict';const nonce=NONCE;const explainMap=EXPLAIN_MAP;
 let silent=false;let manualTheme=false;
 let lockedIds=null;let hoveredNodeId=null;let stageMode=false;let displayMode='dark-hc';
 let compactMode=false;let flowMode=false;let baseVB=null;let currentVB=null;let camAnim=null;
 let activeRegion='all';let isPanning=false;let movedDuringPan=false;
 let panStart={x:0,y:0,vbX:0,vbY:0};
 const getSvg=()=>document.querySelector('.diagram-container svg')||document.querySelector('svg');
 const setRootAndSvgAttr=(attr,val)=>{
  const svg=getSvg();
  if(val===null||val===false||val===''){
   document.documentElement.removeAttribute(attr);
   if(svg)svg.removeAttribute(attr);
  }else{
   const v=String(val);
   document.documentElement.setAttribute(attr,v);
   if(svg)svg.setAttribute(attr,v);
  }
 };
 const fitNodeTexts=()=>{
  const svg=getSvg();if(!svg)return;
  svg.querySelectorAll('[data-node-id]').forEach(g=>{
   const rect=g.querySelector('rect:not(.c-mask)')||g.querySelector('rect');
   if(!rect)return;
   const rw=parseFloat(rect.getAttribute('width')||'240');
   const maxW=Math.max(80,rw-22);
   const fitEl=(el,pad,baseSize,minSize)=>{
    if(!el||!el.getComputedTextLength)return;
    el.removeAttribute('textLength');
    el.removeAttribute('lengthAdjust');
    el.style.removeProperty('font-size');
    const limit=Math.max(60,rw-pad);
    const len=el.getComputedTextLength();
    if(len>limit&&limit>0){
     const scaled=Math.max(minSize,baseSize*(limit/len)*0.97);
     el.style.setProperty('font-size',scaled.toFixed(1)+'px','important');
    }
   };
   const baseLabel=displayMode==='projector'?19:18.5;
   fitEl(g.querySelector('text[data-node-label]'),22,compactMode?21:baseLabel,12.5);
   fitEl(g.querySelector('text[data-detail="context"]'),18,13,10);
   void maxW;
  });
 };
 const computeGraphBounds=()=>{
  const svg=getSvg();if(!svg)return null;
  const vbAttr=(svg.getAttribute('viewBox')||'').trim().split(/\\s+/).map(Number);
  const fallback=vbAttr.length===4&&vbAttr.every(Number.isFinite)
   ?{x:vbAttr[0],y:vbAttr[1],w:vbAttr[2],h:vbAttr[3]}:{x:0,y:0,w:1600,h:900};
  const nodes=Array.from(svg.querySelectorAll('[data-node-id]'));
  if(!nodes.length)return fallback;
  let x1=Infinity,y1=Infinity,x2=-Infinity,y2=-Infinity;
  nodes.forEach(n=>{
   const r=n.querySelector('rect:not(.c-mask)')||n.querySelector('rect');
   if(!r)return;
   const x=parseFloat(r.getAttribute('x')||'0'),y=parseFloat(r.getAttribute('y')||'0');
   const w=parseFloat(r.getAttribute('width')||'0'),h=parseFloat(r.getAttribute('height')||'0');
   if(w>0&&h>0){x1=Math.min(x1,x);y1=Math.min(y1,y);x2=Math.max(x2,x+w);y2=Math.max(y2,y+h);}
  });
  const leg=svg.querySelector('[data-legend]');
  if(leg&&leg.getBBox){
   try{
    const lb=leg.getBBox();
    if(lb&&lb.width>0&&lb.height>0){
     x1=Math.min(x1,lb.x);y1=Math.min(y1,lb.y);
     x2=Math.max(x2,lb.x+lb.width);y2=Math.max(y2,lb.y+lb.height);
    }
   }catch{}
  }
  if(!Number.isFinite(x1))return fallback;
  const padX=44,padTop=68,padBottom=28;
  return{x:Math.max(0,x1-padX),y:Math.max(0,y1-padTop),
   w:(x2-x1)+padX*2,h:(y2-y1)+padTop+padBottom};
 };
 const getNodeBoxes=()=>{
  const svg=getSvg();const boxes=[];
  if(!svg)return boxes;
  svg.querySelectorAll('[data-node-id]').forEach(n=>{
   const r=n.querySelector('rect:not(.c-mask)')||n.querySelector('rect');
   if(!r)return;
   const x=parseFloat(r.getAttribute('x')||'0'),y=parseFloat(r.getAttribute('y')||'0');
   const w=parseFloat(r.getAttribute('width')||'0'),h=parseFloat(r.getAttribute('height')||'0');
   const cls=r.getAttribute('class')||'';
   const isData=/\\bc-(database|messagebus|external)\\b/.test(cls);
   if(w>0&&h>0)boxes.push({id:n.getAttribute('data-node-id')||'',x,y,w,h,cy:y+h/2,isData});
  });
  return boxes;
 };
 const computeRegionState=(region)=>{
  if(!baseVB)baseVB=computeGraphBounds();
  if(!baseVB)return {vb:null,ids:null};
  if(region==='all')return {vb:{...baseVB},ids:null};
  const boxes=getNodeBoxes();
  if(boxes.length<3)return {vb:{...baseVB},ids:null};
  const maxY=Math.max(...boxes.map(b=>b.y+b.h));
  const dataBoxes=boxes.filter(b=>b.isData||b.cy>=maxY-110);
  const upperBoxes=boxes.filter(b=>!b.isData&&b.cy<maxY-110);
  const picked=region==='upper'
   ?(upperBoxes.length>=2?upperBoxes:boxes)
   :(dataBoxes.length>=1?dataBoxes:boxes);
  const ids=new Set(picked.map(b=>b.id));
  const x1=Math.min(...picked.map(b=>b.x))-48;
  const y1=Math.min(...picked.map(b=>b.y))-(region==='data'?145:64);
  const x2=Math.max(...picked.map(b=>b.x+b.w))+48;
  const y2=Math.max(...picked.map(b=>b.y+b.h))+44;
  return {
   vb:{x:Math.max(0,x1),y:Math.max(0,y1),w:Math.max(460,x2-x1),h:Math.max(260,y2-y1)},
   ids
  };
 };
 const applyViewBox=(vb,report=true)=>{
  const svg=getSvg();if(!svg||!vb)return;
  currentVB={...vb};
  svg.setAttribute('viewBox',
   vb.x.toFixed(1)+' '+vb.y.toFixed(1)+' '+vb.w.toFixed(1)+' '+vb.h.toFixed(1));
  if(report&&baseVB){
   const pct=Math.max(25,Math.min(400,Math.round((baseVB.w/vb.w)*100)));
   parent.postMessage({type:'architecture-zoom',nonce,percent:pct,region:activeRegion},'*');
  }
 };
 const animateViewBox=(target,dur=280)=>{
  if(!target)return;
  if(camAnim)cancelAnimationFrame(camAnim);
  const start=currentVB?{...currentVB}:{...target};
  const t0=performance.now();
  const step=(now)=>{
   const p=Math.min(1,(now-t0)/dur);
   const ease=1-Math.pow(1-p,3);
   applyViewBox({
    x:start.x+(target.x-start.x)*ease,y:start.y+(target.y-start.y)*ease,
    w:start.w+(target.w-start.w)*ease,h:start.h+(target.h-start.h)*ease
   },p>=1);
   if(p<1)camAnim=requestAnimationFrame(step);
   else camAnim=null;
  };
  camAnim=requestAnimationFrame(step);
 };
 const zoomBy=(factor,cx=null,cy=null)=>{
  if(!baseVB)baseVB=computeGraphBounds();
  if(!currentVB)currentVB={...baseVB};
  if(!baseVB||!currentVB)return;
  const newW=Math.max(baseVB.w*0.28,Math.min(baseVB.w*2.4,currentVB.w*factor));
  const aspect=baseVB.h/Math.max(1,baseVB.w);
  const newH=newW*aspect;
  const ax=cx!==null?cx:currentVB.x+currentVB.w/2;
  const ay=cy!==null?cy:currentVB.y+currentVB.h/2;
  const rx=(ax-currentVB.x)/currentVB.w,ry=(ay-currentVB.y)/currentVB.h;
  activeRegion='';
  applyViewBox({x:ax-newW*rx,y:ay-newH*ry,w:newW,h:newH},true);
 };
 const applyTheme=(theme)=>{
  if(!['light','dark'].includes(theme))return;
  document.documentElement.dataset.theme=theme;
  delete document.body.dataset.theme;
  const btn=document.getElementById('btn-theme');
  if(btn)btn.setAttribute('aria-pressed',theme==='light'?'true':'false');
  const lbl=document.getElementById('theme-label');
  if(lbl)lbl.textContent=theme==='dark'?'Chế độ tối':'Chế độ sáng';
 };
 const applyDisplayMode=(mode)=>{
  const next=mode==='projector'?'projector':'dark-hc';
  displayMode=next;
  setRootAndSvgAttr('data-sr-mode',next);
  applyTheme(next==='projector'?'light':'dark');
  requestAnimationFrame(fitNodeTexts);
 };
 const applyCompact=(on)=>{
  compactMode=Boolean(on);
  setRootAndSvgAttr('data-sr-compact',compactMode?'true':null);
  requestAnimationFrame(fitNodeTexts);
 };
 const applyFlow=(on)=>{
  flowMode=Boolean(on);
  setRootAndSvgAttr('data-sr-flow',flowMode?'true':null);
 };
 const applyStage=(on)=>{
  stageMode=Boolean(on);
  setRootAndSvgAttr('data-sr-stage',stageMode?'true':null);
  if(stageMode){
   baseVB=computeGraphBounds();
   activeRegion='all';
   if(baseVB)applyViewBox(baseVB,true);
  }
  requestAnimationFrame(fitNodeTexts);
 };
 const byAttr=(sel,attr,val)=>Array.from(
  document.querySelectorAll(sel)).find(el=>el.getAttribute(attr)===val)||null;
 const neighborhoodOf=(centerId,dir=null)=>{
  const set=new Set([centerId]);
  document.querySelectorAll('[data-edge-from][data-edge-to]').forEach(ed=>{
   if(ed.dataset.srLeafHidden==='1')return;
   const f=ed.getAttribute('data-edge-from'),t=ed.getAttribute('data-edge-to');
   if(dir==='in'){if(t===centerId)set.add(f);}
   else if(dir==='out'){if(f===centerId)set.add(t);}
   else if(f===centerId||t===centerId){set.add(f);set.add(t);}
  });
  return set;
 };
 const countDirectEdges=(centerId)=>{
  let inCount=0,outCount=0;
  const seen=new Set();
  document.querySelectorAll('path[data-edge-from][data-edge-to]').forEach(ed=>{
   if(ed.dataset.srLeafHidden==='1')return;
   const f=ed.getAttribute('data-edge-from'),t=ed.getAttribute('data-edge-to');
   const key=(ed.getAttribute('data-edge-id')||'')+'|'+f+'|'+t;
   if(seen.has(key))return;
   seen.add(key);
   if(t===centerId)inCount++;
   if(f===centerId)outCount++;
  });
  return {inCount,outCount};
 };
 let directReachMode=null;
 let activePassportId=null;
 const syncDirectPassportReach=(explicitId=null)=>{
  const chip=document.getElementById('focus-chip');
  if(!chip||chip.hidden)return;
  const idEl=document.getElementById('focus-id');
  const nid=explicitId||activePassportId||(idEl?(idEl.textContent||'').trim():'');
  if(!nid)return;
  activePassportId=nid;
  const counts=countDirectEdges(nid);
  const upEl=document.getElementById('focus-reach-upstream-count');
  const dnEl=document.getElementById('focus-reach-downstream-count');
  const upBtn=document.getElementById('btn-reach-upstream');
  const dnBtn=document.getElementById('btn-reach-downstream');
  const reachLbl=chip.querySelector('.semantic-passport-reach-label');
  if(reachLbl)reachLbl.textContent='KẾT NỐI TRỰC TIẾP';
  if(upEl)upEl.textContent=String(counts.inCount);
  if(dnEl)dnEl.textContent=String(counts.outCount);
  if(upBtn){
   const sp=upBtn.querySelector('span');if(sp)sp.textContent='Gọi vào';
   upBtn.disabled=counts.inCount===0;
   upBtn.setAttribute('aria-pressed',directReachMode==='in'?'true':'false');
  }
  if(dnBtn){
   const sp=dnBtn.querySelector('span');if(sp)sp.textContent='Gọi ra';
   dnBtn.disabled=counts.outCount===0;
   dnBtn.setAttribute('aria-pressed',directReachMode==='out'?'true':'false');
  }
  const st=document.getElementById('focus-reach-status');
  if(st){
   if(directReachMode==='in'){
    st.textContent='Đang lọc '+counts.inCount+' dịch vụ gọi vào trực tiếp';
    st.hidden=false;
   }else if(directReachMode==='out'){
    st.textContent='Đang lọc '+counts.outCount+' thành phần gọi ra trực tiếp';
    st.hidden=false;
   }else{
    st.textContent='';
    st.hidden=true;
   }
  }
 };
 const postSpotlight=(centerId)=>{
  if(!centerId){
   parent.postMessage({type:'architecture-spotlight',nonce,id:null},'*');
   return;
  }
  const el=byAttr('svg [data-node-id]','data-node-id',centerId);
  const lblEl=el?el.querySelector('text[data-node-label]'):null;
  const label=lblEl?(lblEl.textContent||'').trim():centerId;
  const counts=countDirectEdges(centerId);
  parent.postMessage({
   type:'architecture-spotlight',nonce,id:centerId,label,
   inCount:counts.inCount,outCount:counts.outCount
  },'*');
 };
 let regionFilterIds=null;
 const applyVisualFocus=(activeSet,anchorId,isRegion=false,edgeDir=null)=>{
  const has=Boolean(activeSet&&activeSet.size);
  setRootAndSvgAttr('data-sr-focus',has&&!isRegion?'true':null);
  setRootAndSvgAttr('data-sr-region-filter',has&&isRegion?'true':null);
  document.querySelectorAll('[data-node-id]').forEach(n=>{
   if(n.dataset.srLeafHidden==='1')return;
   const nid=n.getAttribute('data-node-id');
   const hit=!has||activeSet.has(nid);
   n.style.opacity=has?(hit?'1':(isRegion?'.10':'.07')):'';
   if(has){
    n.setAttribute('data-sr-dim',hit?'0':'1');
    n.setAttribute('data-sr-selected',anchorId&&nid===anchorId?'1':'0');
   }else{
    n.removeAttribute('data-sr-dim');
    n.removeAttribute('data-sr-selected');
   }
   n.style.filter=anchorId&&nid===anchorId?'drop-shadow(0 0 12px rgba(15,118,110,0.45))':'';
  });
  let anchorHasIn=false;
  if(has&&anchorId&&edgeDir!=='out'){
   document.querySelectorAll('path[data-edge-from][data-edge-to]').forEach(ed=>{
    if(ed.dataset.srLeafHidden!=='1'&&ed.getAttribute('data-edge-to')===anchorId)anchorHasIn=true;
   });
  }
  document.querySelectorAll('[data-edge-from][data-edge-to]').forEach(ed=>{
   if(ed.dataset.srLeafHidden==='1')return;
   const f=ed.getAttribute('data-edge-from'),t=ed.getAttribute('data-edge-to');
   let hit=true;
   if(has){
    if(anchorId){
     if(edgeDir==='in'){hit=(t===anchorId);}
     else if(edgeDir==='out'){hit=(f===anchorId);}
     else{hit=(f===anchorId||t===anchorId);}
    }
    else if(isRegion&&activeRegion==='data'){hit=(activeSet.has(f)||activeSet.has(t));}
    else{hit=(activeSet.has(f)&&activeSet.has(t));}
   }
   const dimVal=isRegion?'.10':'.06';
   ed.style.opacity=has?(hit?'1':dimVal):'';
   if(has){
    ed.setAttribute('data-sr-dim',hit?'0':'1');
    ed.setAttribute('data-sr-highlight',hit&&anchorId?'1':'0');
   }else{
    ed.removeAttribute('data-sr-dim');
    ed.removeAttribute('data-sr-highlight');
   }
   if(ed.tagName&&ed.tagName.toLowerCase()==='path'){
    const role=(hit&&anchorId)?((t===anchorId||!anchorHasIn)?'in':'out'):'';
    let ov=ed.nextElementSibling;
    while(ov&&ov.hasAttribute('data-ambient-flow-overlay')){
     if(has){
      ov.setAttribute('data-sr-dim',hit?'0':'1');
      ov.setAttribute('data-sr-highlight',hit&&anchorId?'1':'0');
      if(role)ov.setAttribute('data-sr-focus-role',role);
      else ov.removeAttribute('data-sr-focus-role');
     }else{
      ov.removeAttribute('data-sr-dim');
      ov.removeAttribute('data-sr-highlight');
      ov.removeAttribute('data-sr-focus-role');
     }
     ov=ov.nextElementSibling;
    }
   }
   const wrap=ed.closest('[data-graph-role="automatic-crossover"]');
   if(wrap){
    wrap.style.opacity=has?(hit?'1':dimVal):'';
    if(has)wrap.setAttribute('data-sr-dim',hit?'0':'1');
    else wrap.removeAttribute('data-sr-dim');
   }
  });
 };
 const refreshFocus=()=>{
  if(hoveredNodeId){applyVisualFocus(neighborhoodOf(hoveredNodeId),hoveredNodeId,false,null);return;}
  if(lockedIds&&lockedIds.set.size){applyVisualFocus(lockedIds.set,lockedIds.anchor,false,lockedIds.dir||null);return;}
  if(regionFilterIds&&regionFilterIds.size){applyVisualFocus(regionFilterIds,null,true,null);return;}
  applyVisualFocus(null,null,false,null);
 };
 document.addEventListener('mouseover',e=>{
  const node=e.target&&e.target.closest?e.target.closest('svg [data-node-id]'):null;
  const nid=node?node.getAttribute('data-node-id'):null;
  if(nid&&nid!==hoveredNodeId){hoveredNodeId=nid;refreshFocus();}
 },true);
 document.addEventListener('mouseout',e=>{
  if(!hoveredNodeId)return;
  const fromNode=e.target&&e.target.closest?e.target.closest('svg [data-node-id]'):null;
  const rt=e.relatedTarget;
  const toNode=rt&&rt.closest?rt.closest('svg [data-node-id]'):null;
  if(fromNode&&fromNode!==toNode){
   hoveredNodeId=toNode?toNode.getAttribute('data-node-id'):null;
   refreshFocus();
  }
 },true);
 document.addEventListener('mousedown',e=>{
  if(!stageMode||e.button!==0)return;
  if(e.target&&e.target.closest&&e.target.closest('[data-node-id],button,a'))return;
  const svg=getSvg();if(!svg)return;
  if(!baseVB)baseVB=computeGraphBounds();
  if(!currentVB)currentVB={...baseVB};
  isPanning=true;movedDuringPan=false;
  panStart={x:e.clientX,y:e.clientY,vbX:currentVB.x,vbY:currentVB.y};
 },true);
 window.addEventListener('mousemove',e=>{
  if(!isPanning||!stageMode||!currentVB)return;
  const dx=e.clientX-panStart.x,dy=e.clientY-panStart.y;
  if(Math.abs(dx)>3||Math.abs(dy)>3)movedDuringPan=true;
  const svg=getSvg();if(!svg)return;
  const rect=svg.getBoundingClientRect();
  const scale=Math.max(currentVB.w/Math.max(1,rect.width),currentVB.h/Math.max(1,rect.height));
  applyViewBox({x:panStart.vbX-dx*scale,y:panStart.vbY-dy*scale,w:currentVB.w,h:currentVB.h},false);
 });
 window.addEventListener('mouseup',()=>{isPanning=false;});
 document.addEventListener('wheel',e=>{
  if(!stageMode)return;
  const svg=getSvg();if(!svg)return;
  e.preventDefault();
  if(!baseVB)baseVB=computeGraphBounds();
  if(!currentVB)currentVB={...baseVB};
  const rect=svg.getBoundingClientRect();
  const mx=currentVB.x+((e.clientX-rect.left)/Math.max(1,rect.width))*currentVB.w;
  const my=currentVB.y+((e.clientY-rect.top)/Math.max(1,rect.height))*currentVB.h;
  zoomBy(e.deltaY>0?1.12:0.89,mx,my);
 },{passive:false,capture:true});
 document.addEventListener('click',e=>{
  if(silent)return;
  if(stageMode&&movedDuringPan){movedDuringPan=false;return;}
  const present=e.target.closest('#btn-present');
  if(present){e.preventDefault();e.stopImmediatePropagation();
   parent.postMessage({type:'architecture-fullscreen',nonce},'*');return;}
  const themeBtn=e.target.closest('#btn-theme');
  if(themeBtn){e.preventDefault();e.stopImmediatePropagation();
   manualTheme=true;
   const next=document.documentElement.getAttribute('data-theme')==='dark'?'projector':'dark-hc';
   applyDisplayMode(next);return;}
  const reachBtn=e.target.closest('#btn-reach-upstream,#btn-reach-downstream');
  if(reachBtn){e.preventDefault();e.stopImmediatePropagation();
   const idEl=document.getElementById('focus-id');
   const nid=activePassportId||(idEl?(idEl.textContent||'').trim():'');
   if(!nid)return;
   const want=reachBtn.id==='btn-reach-upstream'?'in':'out';
   directReachMode=directReachMode===want?null:want;
   lockedIds={set:neighborhoodOf(nid,directReachMode),anchor:nid,dir:directReachMode};
   refreshFocus();
   syncDirectPassportReach(nid);
   return;}
  const clearFocusBtn=e.target.closest('#btn-focus-clear');
  if(clearFocusBtn){directReachMode=null;activePassportId=null;lockedIds=null;hoveredNodeId=null;refreshFocus();}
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
  if(node){
   const nid=node.getAttribute('data-node-id');
   if(stageMode&&lockedIds&&lockedIds.anchor===nid){
    lockedIds=null;hoveredNodeId=null;refreshFocus();postSpotlight(null);
    return;
   }
   directReachMode=null;
   activePassportId=nid;
   lockedIds={set:neighborhoodOf(nid,null),anchor:nid,dir:null};
   refreshFocus();
   if(stageMode){e.stopImmediatePropagation();postSpotlight(nid);}
   dockPassportAwayFrom(nid);
   requestAnimationFrame(()=>syncDirectPassportReach(nid));
   parent.postMessage({type:'architecture-node',nonce,id:nid},'*');
  }else if(e.target.closest('svg')&&!e.target.closest('.toolbar,button,a,.menu,.dropdown')){
   directReachMode=null;activePassportId=null;lockedIds=null;hoveredNodeId=null;refreshFocus();
   if(stageMode)postSpotlight(null);
  }
  const a=e.target.closest('a');if(a&&!a.hasAttribute('download'))e.preventDefault();},true);
 document.addEventListener('keydown',e=>{
  if(stageMode&&['1','2'].includes(e.key)){
   const m=e.key==='1'?'projector':'dark-hc';
   applyDisplayMode(m);
   parent.postMessage({type:'architecture-mode-shortcut',nonce,mode:m},'*');
   return;
  }
  if(e.key==='Escape'){
   if(stageMode&&lockedIds&&lockedIds.anchor){
    lockedIds=null;hoveredNodeId=null;refreshFocus();postSpotlight(null);return;
   }
   lockedIds=null;hoveredNodeId=null;regionFilterIds=null;refreshFocus();
   parent.postMessage({type:'architecture-close',nonce},'*');}});
 addEventListener('message',e=>{if(e.source!==parent||e.data?.nonce!==nonce)return;
  if(e.data.type==='architecture-stage'){
   regionFilterIds=null;applyStage(Boolean(e.data.stage));refreshFocus();return;}
  if(e.data.type==='architecture-display-mode'){
   manualTheme=true;applyDisplayMode(e.data.mode);return;}
  if(e.data.type==='architecture-compact-labels'){applyCompact(Boolean(e.data.compact));return;}
  if(e.data.type==='architecture-flow-animate'){applyFlow(Boolean(e.data.enabled));return;}
  if(e.data.type==='architecture-live-motion'){setLiveMotion(Boolean(e.data.enabled));return;}
  if(e.data.type==='architecture-camera'){
   if(!baseVB)baseVB=computeGraphBounds();
   if(e.data.action==='region'){
    activeRegion=e.data.region||'all';
    const st=computeRegionState(activeRegion);
    regionFilterIds=st.ids;
    lockedIds=null;hoveredNodeId=null;
    if(stageMode)postSpotlight(null);
    refreshFocus();
    animateViewBox(st.vb);
   }else if(e.data.action==='zoom'&&typeof e.data.factor==='number'){
    zoomBy(e.data.factor);
   }else if(e.data.action==='reset'){
    activeRegion='all';
    regionFilterIds=null;
    refreshFocus();
    animateViewBox(computeRegionState('all').vb);
   }
   return;
  }
  if(e.data.type==='architecture-clear-spotlight'){
   lockedIds=null;hoveredNodeId=null;refreshFocus();postSpotlight(null);return;
  }
  if(e.data.type==='architecture-theme'&&['light','dark'].includes(e.data.theme)){
   if(!manualTheme||e.data.force){
    applyDisplayMode(e.data.theme==='light'?'projector':'dark-hc');
   }
   if(window.__smartRegressionPrintSvg){try{
    parent.postMessage({type:'architecture-print',nonce,
     svg:window.__smartRegressionPrintSvg()},'*');
   }catch{}}}
  if(e.data.type==='architecture-focus'&&Array.isArray(e.data.ids)){
   const anchor=typeof e.data.anchorId==='string'&&e.data.anchorId?e.data.anchorId:null;
   if(!e.data.ids.length&&!anchor){lockedIds=null;}
   else if(anchor){lockedIds={set:neighborhoodOf(anchor),anchor};}
   else{lockedIds={set:new Set(e.data.ids),anchor:null};}
   refreshFocus();}
  if(e.data.type==='architecture-leaves'&&Array.isArray(e.data.hiddenIds)){
   const hide=new Set(e.data.hiddenIds);
   document.querySelectorAll('[data-node-id]').forEach(n=>{
    const off=hide.has(n.getAttribute('data-node-id'));
    n.dataset.srLeafHidden=off?'1':'0';
    n.style.opacity=off?'0':'1';
    n.style.pointerEvents=off?'none':'';});
   document.querySelectorAll('[data-edge-from][data-edge-to]').forEach(ed=>{
    const f=ed.getAttribute('data-edge-from'),t=ed.getAttribute('data-edge-to');
    const off=hide.has(f)||hide.has(t);
    ed.dataset.srLeafHidden=off?'1':'0';
    ed.style.opacity=off?'0':'1';
    ed.style.pointerEvents=off?'none':'';});}
  if(e.data.type==='architecture-select'){
   const fire=(el,ev)=>{silent=true;try{el.dispatchEvent(ev);}finally{silent=false;}};
   const pickNode=id=>{
    const el=id?byAttr('svg [data-node-id]','data-node-id',id):null;
    if(el){
     lockedIds={set:neighborhoodOf(id),anchor:id};
     refreshFocus();
     if(stageMode)postSpotlight(id);
     fire(el,new MouseEvent('click',{bubbles:true}));
    }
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
  }});
 const relabelLegend=()=>{
  const map={
   Frontend:'Client App',Backend:'Service',
   Cloud:'Gateway / Edge',External:'External Service'
  };
  document.querySelectorAll('.legend-item,.legend-label,[data-legend-label]').forEach(el=>{
   Array.from(el.childNodes).forEach(n=>{
    if(n.nodeType===3){
     const t=n.textContent.trim();
     if(map[t])n.textContent=n.textContent.replace(t,map[t]);
    }
   });
  });
 };
 const renderRichExplanation=nid=>{
  const body=document.getElementById('focus-explanation-body');
  const titleEl=document.getElementById('focus-explanation-title');
  const chip=document.getElementById('focus-chip');
  const info=nid?explainMap[nid]:null;
  if(!body||!info)return;
  if(titleEl)titleEl.textContent=info.title;
  body.textContent='';
  if(chip){
   chip.style.height='auto';
   requestAnimationFrame(()=>{
    if(chip.getAttribute('data-explaining')==='true')chip.style.height='auto';
   });
  }
  const mkGhBtn=(path,line)=>{
   const b=document.createElement('button');
   b.type='button';b.className='sr-exp-gh';b.textContent='GitHub ↗';
   b.title='Mở file bằng chứng trên GitHub';
   b.addEventListener('click',ev=>{
    ev.stopPropagation();
    parent.postMessage({type:'architecture-open-github',nonce,path,line:line||1},'*');
   });
   return b;
  };
  if(info.summary){
   const roleEl=document.createElement('p');roleEl.className='sr-exp-role';
   roleEl.textContent=info.summary;
   body.appendChild(roleEl);
  }
  if(info.src&&info.src.path){
   const box=document.createElement('div');box.className='sr-exp-src';
   const c=document.createElement('code');
   c.textContent=info.src.path+(info.src.line?':L'+info.src.line:'');
   c.title=c.textContent;
   box.appendChild(c);box.appendChild(mkGhBtn(info.src.path,info.src.line));
   body.appendChild(box);
  }
  const addSection=(heading,items,arrow)=>{
   if(!items||!items.length)return;
   const sec=document.createElement('div');sec.className='sr-exp-sec';
   const h=document.createElement('div');h.className='sr-exp-sec-title';
   h.textContent=heading+' ('+items.length+')';
   sec.appendChild(h);
   items.forEach(item=>{
    const row=document.createElement('div');row.className='sr-exp-item';
    const top=document.createElement('div');top.className='sr-exp-top';
    const name=document.createElement('strong');
    name.textContent=arrow+' '+item.peer;
    top.appendChild(name);
    if(item.proto){
     const badge=document.createElement('span');badge.className='sr-exp-badge';
     badge.textContent=item.proto;top.appendChild(badge);
    }
    row.appendChild(top);
    if(item.why){
     const desc=document.createElement('p');desc.className='sr-exp-desc';
     desc.textContent=item.why;
     row.appendChild(desc);
    }
    if(item.path){
     const bot=document.createElement('div');bot.className='sr-exp-bot';
     const fileEl=document.createElement('span');fileEl.className='sr-exp-file';
     const fileRef=item.path+(item.line?':L'+item.line:'');
     fileEl.textContent=fileRef;fileEl.title=fileRef;
     bot.appendChild(fileEl);
     bot.appendChild(mkGhBtn(item.path,item.line));
     row.appendChild(bot);
    }
    sec.appendChild(row);
   });
   body.appendChild(sec);
  };
  addSection('Gọi đi',info.out,'→');
  addSection('Được gọi vào',info.in,'←');
 };
 const expEl=document.getElementById('focus-explanation');
 if(expEl&&typeof MutationObserver!=='undefined'){
  new MutationObserver(()=>{
   if(!expEl.hidden){
    const sel=document.querySelector('svg [data-node-id][data-focus-selected]');
    const cur=lockedIds&&lockedIds.anchor?lockedIds.anchor
     :(sel?sel.getAttribute('data-node-id')||'':'');
    if(cur)renderRichExplanation(cur);
   }
  }).observe(expEl,{attributes:true,attributeFilter:['hidden']});
 }
 const dockPassportAwayFrom=nid=>{
  const place=()=>{
   const chip=document.querySelector('.focus-chip');
   const box=document.querySelector('.diagram-container');
   if(!chip||chip.hidden||!box||chip.hasAttribute('data-manual-placement'))return;
   const target=nid
    ?byAttr('svg [data-node-id]','data-node-id',nid)
    :document.querySelector('svg [data-node-id][data-focus-selected]');
   if(!target)return;
   const br=box.getBoundingClientRect(),nr=target.getBoundingClientRect();
   const cr=chip.getBoundingClientRect();
   const chipW=cr.width||240;
   const leftEnd=br.left+12+chipW+14;
   const rightStart=br.right-12-chipW-14;
   const nodeMid=(nr.left+nr.right)/2;
   const boxMid=(br.left+br.right)/2;
   const overlapsLeft=nr.left<leftEnd;
   const overlapsRight=nr.right>rightStart;
   if(overlapsLeft&&(!overlapsRight||nodeMid<boxMid)){
    chip.style.left='auto';chip.style.right='12px';
   }else{
    chip.style.right='auto';chip.style.left='12px';
   }
  };
  requestAnimationFrame(()=>requestAnimationFrame(place));
 };
 const passportEl=document.querySelector('.focus-chip');
 if(passportEl&&typeof MutationObserver!=='undefined'){
  new MutationObserver(()=>{
   if(!passportEl.hidden){
    dockPassportAwayFrom(null);
    requestAnimationFrame(()=>syncDirectPassportReach(null));
   }else{
    directReachMode=null;activePassportId=null;
   }
  }).observe(passportEl,{attributes:true,attributeFilter:['hidden','data-explaining']});
  const focusIdEl=document.getElementById('focus-id');
  if(focusIdEl){
   new MutationObserver(()=>{
    directReachMode=null;
    const nextId=(focusIdEl.textContent||'').trim();
    if(nextId)requestAnimationFrame(()=>syncDirectPassportReach(nextId));
   }).observe(focusIdEl,{childList:true,characterData:true,subtree:true});
  }
 }
 const setLiveMotion=want=>{
  const btn=document.getElementById('btn-motion');
  if(!btn||btn.disabled)return;
  const isLive=document.documentElement.getAttribute('data-motion')==='live';
  if(want!==isLive)btn.click();
 };
 const alignLiveFlowWaves=()=>{
  const svg=getSvg();if(!svg)return;
  const edgePaths=Array.from(svg.querySelectorAll('path[data-animate="edge"]'));
  if(!edgePaths.length)return;
  const nodeY=new Map();
  svg.querySelectorAll('[data-node-id]').forEach(el=>{
   const id=el.getAttribute('data-node-id');
   if(!id)return;
   try{const b=el.getBBox();if(b&&b.height)nodeY.set(id,b.y+b.height/2);}catch{}
  });
  const ys=Array.from(nodeY.values()).sort((a,b)=>a-b);
  const bands=[];
  ys.forEach(y=>{if(!bands.length||y-bands[bands.length-1]>55)bands.push(y);});
  const tierOf=id=>{
   const y=nodeY.get(id);if(y===undefined)return 0;
   let best=0,dist=1e9;
   bands.forEach((by,i)=>{const d=Math.abs(y-by);if(d<dist){dist=d;best=i;}});
   return best;
  };
  const recs=[];
  edgePaths.forEach(p=>{
   const overlays=[];
   let sib=p.nextElementSibling;
   while(sib&&sib.hasAttribute('data-ambient-flow-overlay')){
    overlays.push(sib);sib=sib.nextElementSibling;
   }
   if(!overlays.length)return;
   const from=p.getAttribute('data-edge-from')||'';
   const to=p.getAttribute('data-edge-to')||'';
   let dashed=false;
   try{const da=getComputedStyle(p).strokeDasharray;dashed=Boolean(da&&da!=='none');}catch{}
   recs.push({from,to,st:tierOf(from),tt:tierOf(to),overlays,dashed});
  });
  if(!recs.length)return;
  const tierHasHoriz=new Set();
  const hasOutDown=new Set();
  recs.forEach(r=>{
   if(r.st===r.tt)tierHasHoriz.add(r.st);
   if(r.tt>r.st)hasOutDown.add(r.from);
  });
  recs.forEach(r=>{
   if(r.tt>r.st){
    const isLeafTarget=!hasOutDown.has(r.to);
    r.slot=r.st*4+(isLeafTarget&&tierHasHoriz.has(r.st)?2:0);
   }else if(r.tt===r.st){
    r.slot=r.st*4+1;
   }else{
    r.slot=r.st*4+3;
   }
  });
  const usedSlots=Array.from(new Set(recs.map(r=>r.slot))).sort((a,b)=>a-b);
  const slotToWave=new Map(usedSlots.map((s,i)=>[s,i]));
  const travel=1.15,handoff=0.2,stepGap=travel+handoff,rest=0.95;
  const cycle=Math.max(4.0,(usedSlots.length-1)*stepGap+travel+rest);
  const pct=sec=>Math.min(100,Math.max(0,(sec/cycle)*100)).toFixed(3)+'%';
  const ease='animation-timing-function:cubic-bezier(0.42,0.08,0.32,1);';
  const rules=[
   '@keyframes sr-wave-comet{0%{stroke-dashoffset:'+
    'calc(var(--flow-len,0px) + var(--flow-shift,0px));opacity:0;'+ease+'}'+
    pct(0.14)+'{opacity:var(--flow-peak,0.92);}'+
    pct(travel)+'{stroke-dashoffset:var(--flow-shift,0px);opacity:var(--flow-peak,0.92);}'+
    pct(travel+0.18)+',100%{stroke-dashoffset:var(--flow-shift,0px);opacity:0;}}',
   '@keyframes sr-wave-wake-solid{0%{stroke-dashoffset:var(--flow-len,0px);'+
    'opacity:var(--flow-peak,0.34);'+ease+'}'+
    pct(travel)+'{stroke-dashoffset:0px;opacity:var(--flow-peak,0.34);}'+
    pct(travel+0.85)+',100%{stroke-dashoffset:0px;opacity:0;}}',
   '@keyframes sr-wave-wake-dashed{0%,'+pct(travel*0.25)+'{opacity:0;}'+
    pct(travel)+'{opacity:var(--flow-peak,0.36);}'+
    pct(travel+0.85)+',100%{opacity:0;}}',
   '@keyframes sr-wave-ripple{0%{r:2px;opacity:var(--flow-peak,0.7);}'+
    pct(0.7)+',100%{r:18px;opacity:0;}}'
  ];
  const nodeArrive=new Map();
  recs.forEach(r=>{
   const wave=slotToWave.get(r.slot)||0;
   const depart=wave*stepGap;
   const arrive=depart+travel;
   if(!nodeArrive.has(r.from)||depart<nodeArrive.get(r.from))nodeArrive.set(r.from,depart);
   if(!nodeArrive.has(r.to)||arrive<nodeArrive.get(r.to))nodeArrive.set(r.to,arrive);
   r.overlays.forEach(el=>{
    if(el.classList.contains('ambient-flow-ripple')){
     el.style.setProperty('--flow-delay',arrive.toFixed(3)+'s');
     el.style.setProperty('--flow-name','sr-wave-ripple');
    }else if(el.classList.contains('ambient-flow-wake')){
     el.style.setProperty('--flow-delay',depart.toFixed(3)+'s');
     el.style.setProperty('--flow-name',r.dashed?'sr-wave-wake-dashed':'sr-wave-wake-solid');
    }else{
     el.style.setProperty('--flow-delay',depart.toFixed(3)+'s');
     el.style.setProperty('--flow-name','sr-wave-comet');
    }
   });
  });
  const base='filter:var(--ambient-node-base-filter,none);';
  const glow='filter:var(--ambient-node-base-filter,) drop-shadow(0 0 11px var(--arrow-emphasis));';
  let ni=0;
  nodeArrive.forEach((at,id)=>{
   const kname='sr-wave-node-'+(ni++);
   rules.push('@keyframes '+kname+'{0%,100%{'+base+'}'+
    pct(Math.max(0,at-0.02))+'{'+base+'}'+
    pct(at+0.12)+','+pct(at+0.48)+'{'+glow+'}'+
    pct(at+1.0)+'{'+base+'}}');
   const el=byAttr('svg [data-node-id]','data-node-id',id);
   if(el)el.querySelectorAll('[data-animate="node"]').forEach(s=>s.style.setProperty('--flow-node-name',kname));
  });
  let kf=document.querySelector('style[data-ambient-flow-keyframes]');
  if(!kf){kf=document.createElement('style');kf.setAttribute('data-ambient-flow-keyframes','true');document.head.appendChild(kf);}
  kf.textContent=rules.join(' ');
  svg.style.setProperty('--flow-cycle',cycle.toFixed(3)+'s');
  document.documentElement.style.setProperty('--flow-cycle-chrome',cycle.toFixed(3)+'s');
 };
 alignLiveFlowWaves();
 setLiveMotion(true);
 relabelLegend();
 applyDisplayMode(document.documentElement.getAttribute('data-theme')==='light'?'projector':'dark-hc');
 const renderedIds=Array.from(document.querySelectorAll('svg [data-node-id]'))
  .map(el=>el.getAttribute('data-node-id')).filter(Boolean);
 parent.postMessage({type:'architecture-ready',nonce,nodeIds:renderedIds},'*');
})();""".replace("NONCE", json.dumps(nonce)).replace("EXPLAIN_MAP", explain_json)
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
