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
from smartregression.adapters.bounded_process import bounded_command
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
                "label": ("AI suy luận · " if e.assessment == "inferred" else "") + e.label,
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
    # materialize a .git directory. Node selection opens verified host evidence.
    for component in candidate["components"]:
        component.pop("sources", None)
    if len(nodes) > 8:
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
    if not _RENDER_SLOTS.acquire(blocking=False):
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
        source.write_text(json.dumps(candidate, ensure_ascii=False), "utf-8")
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
        raw = bounded_command(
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
    bridge = """(()=>{'use strict';const nonce=NONCE;document.addEventListener('click',e=>{
 const node=e.target.closest('[data-node-id]');
 if(node)parent.postMessage(
 {type:'architecture-node',nonce,id:node.getAttribute('data-node-id')},'*');
 const a=e.target.closest('a');if(a&&!a.hasAttribute('download'))e.preventDefault();},true);
 document.addEventListener('keydown',e=>{
 if(e.key==='Escape')parent.postMessage({type:'architecture-close',nonce},'*')});
 addEventListener('message',e=>{if(e.source!==parent||e.data?.nonce!==nonce)return;
 if(e.data.type==='architecture-theme'&&['light','dark'].includes(e.data.theme)){
 document.documentElement.dataset.theme=e.data.theme;
 document.body.dataset.theme=e.data.theme;
 if(window.__smartRegressionPrintSvg){try{
 parent.postMessage({type:'architecture-print',nonce,svg:window.__smartRegressionPrintSvg()},'*');
 }catch{}}}
 if(e.data.type==='architecture-focus'&&Array.isArray(e.data.ids)){
 document.querySelectorAll('[data-node-id]').forEach(n=>n.style.opacity=
 e.data.ids.length&&!e.data.ids.includes(n.getAttribute('data-node-id'))?'.25':'1');}});})();""".replace(
        "NONCE", json.dumps(nonce)
    )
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
