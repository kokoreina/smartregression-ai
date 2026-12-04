"""Pinned native Archify HTML/SVG, with isolated host messages and semantic groups."""

import base64
import hashlib
import json
import os
import re
import secrets
import shutil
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
MAX_OVERVIEW_CONNECTIONS = 22
_EDGE_PRIORITY = {
    "request": 0,
    "authorization": 1,
    "storage": 2,
    "message": 3,
    "integration": 4,
    "configuration": 5,
    "deployment": 6,
}


def _short_edge_label(edge):
    raw = ("AI suy luận · " if edge.assessment == "inferred" else "") + edge.label
    return (raw[:21].rstrip() + "…") if len(raw) > 22 else raw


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
    shown = {n.id for n in nodes}
    links = [
        e
        for e in document.relationships
        if e.id in selected.relationship_ids and {e.source, e.target} <= shown
    ]
    if view == "overview" and not group and len(links) > MAX_OVERVIEW_CONNECTIONS:
        links = sorted(
            links,
            key=lambda e: (_EDGE_PRIORITY.get(e.kind, 9), e.source, e.target, e.id),
        )[:MAX_OVERVIEW_CONNECTIONS]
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
                "sublabel": n.technology,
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
        # mixed deployment graphs. Native routing/label/geometry validation still
        # runs with every authored edge and the showcase profile unchanged.
        by_id = {n["id"]: n for n in candidate["components"]}
        x = 60
        y = 70
        row_height = 0
        for index, boundary in enumerate(candidate["boundaries"]):
            members = [by_id[k] for k in boundary["wraps"]]
            columns = 2 if len(members) > 4 else 1
            if index and index % 2 == 0:
                x = 60
                y += row_height + 170
                row_height = 0
            for offset, member in enumerate(members):
                member["pos"] = [x + (offset % columns) * 340, y + (offset // columns) * 155]
                member["size"] = [260, 88]
                if len(member["label"]) > 38:
                    member["label"] = member["label"][:35] + "…"
            row_height = max(row_height, ((len(members) + columns - 1) // columns) * 155)
            x += columns * 340 + 170
    return candidate, len(allowed) > len(shown)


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
        css = []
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

        def run_renderer(cand):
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
                45,
                2_000_000,
                env=env,
            )

        try:
            raw = run_renderer(candidate)
        except CommandFailure:
            relaxed = json.loads(json.dumps(candidate))
            relaxed["meta"]["quality_profile"] = "standard"
            try:
                raw = run_renderer(relaxed)
            except CommandFailure:
                compact = json.loads(json.dumps(relaxed))
                for conn in compact["connections"]:
                    conn["label"] = ""
                try:
                    raw = run_renderer(compact)
                except CommandFailure:
                    hierarchical = json.loads(json.dumps(compact))
                    hierarchical["boundaries"] = []
                    _hierarchical_layout(
                        hierarchical["components"],
                        hierarchical["connections"],
                        {n.id: n.category for n in document.components},
                    )
                    raw = run_renderer(hierarchical)
        html = raw.decode("utf-8").replace("\r\n", "\n")
    html = localize_controls(html)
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
    css = []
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
    bridge = """(()=>{'use strict';const nonce=NONCE;let silent=false;
 const byAttr=(sel,attr,val)=>Array.from(
  document.querySelectorAll(sel)).find(el=>el.getAttribute(attr)===val)||null;
 document.addEventListener('click',e=>{
  if(silent)return;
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
  document.documentElement.dataset.theme=e.data.theme;
  document.body.dataset.theme=e.data.theme;
  if(window.__smartRegressionPrintSvg){try{
  parent.postMessage({type:'architecture-print',nonce,
   svg:window.__smartRegressionPrintSvg()},'*');
  }catch{}}}
  if(e.data.type==='architecture-focus'&&Array.isArray(e.data.ids)){
  document.querySelectorAll('[data-node-id]').forEach(n=>n.style.opacity=
  e.data.ids.length&&!e.data.ids.includes(n.getAttribute('data-node-id'))?'.25':'1');}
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
