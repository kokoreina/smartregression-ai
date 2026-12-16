"""Pure deterministic service-level change impact aggregator & AI packet builder.

Never imports FastAPI, SQLAlchemy, or LLM SDKs. Maps file-level CommitImpact
results onto the analyzed microservice architecture overview and computes
cross-service blast radius plus strict allowlist validation for optional AI
service summaries.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict

from smartregression.core.collaboration import extract_watch_service_options
from smartregression.core.explorer.assistant_policy import safe_output
from smartregression.core.retrieval.exclusions import contains_recognized_secret

_LAYER_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Kiểm thử", ("/test", "/tests", "/__tests__", ".test.", ".spec.", "test_")),
    ("API / Routes", ("/routes", "/route", "/api", "/controllers", "/controller", "/endpoints")),
    (
        "Database / Dữ liệu",
        (
            "/data",
            "/db",
            "/database",
            "/models",
            "/model",
            "/migrations",
            "/repositories",
            "/repository",
            "/schema",
            "sql",
        ),
    ),
    ("Xác thực / Middleware", ("/auth", "/middleware", "/security", "/guard", "jwt", "oauth")),
    (
        "UI / Giao diện",
        ("/pages", "/components", "/views", "/templates", "/styles", ".tsx", ".jsx", ".css"),
    ),
    (
        "Nghiệp vụ / Service",
        ("/services", "/service", "/core", "/domain", "/application", "/handlers", "/usecases"),
    ),
    (
        "Cấu hình / Hạ tầng",
        (
            "docker",
            "compose",
            "nginx",
            "helm",
            "k8s",
            "terraform",
            ".tf",
            ".yml",
            ".yaml",
            ".json",
            ".toml",
            "config",
            ".env",
        ),
    ),
)

_SHARED_INFRA_ID = "service:shared-infra"
_SHARED_INFRA_LABEL = "Cấu hình & Hạ tầng chung"

_BOUNDARY_LAYERS = frozenset(
    {
        "API / Routes",
        "Database / Dữ liệu",
        "Xác thực / Middleware",
        "Cấu hình / Hạ tầng",
    }
)
_CORE_SHARED_LAYERS = frozenset({"Database / Dữ liệu", "Xác thực / Middleware"})
_EVENT_PATH_TOKENS = (
    "amqp",
    "rabbitmq",
    "kafka",
    "queue",
    "event",
    "broker",
    "consumer",
    "publisher",
    "messaging",
)
_UI_CONTAINED_EXTS = (".jsx", ".tsx", ".vue", ".svelte", ".css", ".scss", ".less", ".html", ".md")
_PROXY_CONFIG_TOKENS = (
    "nginx",
    "docker",
    "compose",
    "vite.config",
    "next.config",
    "webpack",
    "package.json",
    ".env",
    "/config/",
    "/api/",
    "proxy",
)
_COMPOSE_FILENAMES = frozenset(
    {
        "docker-compose.yml",
        "docker-compose.yaml",
        "compose.yml",
        "compose.yaml",
    }
)
_GENERIC_ROUTE_SEGMENTS = frozenset(
    {"api", "v1", "v2", "v3", "health", "healthz", "status", "metrics", "src", "index", "public"}
)
_ROUTE_DEF_RE = re.compile(
    r"""(?:router|app|bp|blueprint)\.(?:get|post|put|patch|delete|all|use|route)\s*\(\s*['"`](/[^'"`\s]{1,90})['"`]""",
    re.IGNORECASE,
)
_PY_ROUTE_RE = re.compile(
    r"""@(?:app|router|bp)\.(?:get|post|put|patch|delete|route)\s*\(\s*['"](/[^'"\s]{1,90})['"]""",
    re.IGNORECASE,
)
_QUEUE_CALL_RE = re.compile(
    r"""(?:assertQueue|sendToQueue|consume|bindQueue|publish|assertExchange)\s*\(\s*['"`]([a-zA-Z0-9_.:-]{2,64})['"`]""",
    re.IGNORECASE,
)
_CALLER_URL_PATH_RE = re.compile(
    r"""['"`](?:https?://[^'"`\s/]{1,120})?(/[a-zA-Z0-9_:.-]+(?:/[a-zA-Z0-9_:.-]+){0,5})/?['"`]"""
)
_INTERNAL_HASH_ID_RE = re.compile(r"\s*\(\s*s[0-9a-f]{18,28}\s*\)")
_STRAY_CJK_HANGUL_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]+")


def sanitize_service_ai_text(val: object, max_len: int = 800, default: str = "") -> str:
    """Strip internal hash IDs and stray CJK/Hangul artifacts from Vietnamese AI output."""
    text = _INTERNAL_HASH_ID_RE.sub("", str(val or ""))
    text = _STRAY_CJK_HANGUL_RE.sub("", text)
    text = re.sub(r"\s+", " ", text.strip())
    if not text or not safe_output(text):
        return default
    return text[:max_len]


def sanitize_service_deep_ai_dict(payload: dict) -> dict:
    """Sanitize a stored ServiceDeepAiExplanation dict on read to keep legacy cache clean."""
    if not isinstance(payload, dict):
        return payload
    cleaned = dict(payload)
    for field, limit in (
        ("headline", 320),
        ("what_changed", 700),
        ("impact_detail", 800),
        ("who_should_care", 320),
    ):
        if field in cleaned and isinstance(cleaned[field], str):
            sanitized = sanitize_service_ai_text(cleaned[field], limit, cleaned[field][:limit])
            cleaned[field] = sanitized
    for list_field in ("recommended_checks", "limitations"):
        if isinstance(cleaned.get(list_field), list):
            cleaned[list_field] = [
                sanitize_service_ai_text(item, 320, str(item)[:320])
                for item in cleaned[list_field]
                if str(item or "").strip()
            ]
    return cleaned


def _short_path(path: str) -> str:
    parts = [p for p in path.replace("\\", "/").split("/") if p]
    return "/".join(parts[-2:]) if len(parts) >= 2 else path


def _is_test_or_doc_path(path: str) -> bool:
    low = "/" + path.strip().replace("\\", "/").lower()
    if low.endswith((".md", ".txt", ".rst")) or "/docs/" in low:
        return True
    return any(
        tok in low for tok in ("/test/", "/tests/", "/__tests__/", ".test.", ".spec.", "test_")
    )


def _classify_boundary_scope(
    changed_paths: list[str],
    affected_paths: set[str],
    changed_layers: list[str],
    affected_layers: list[str],
    category: str,
) -> str:
    """Classify whether edits in a service touch an external boundary or stay contained."""
    if changed_paths and all(_is_test_or_doc_path(p) for p in changed_paths):
        return "contained"
    if category in {"frontend", "mobile"} and changed_paths:
        all_ui_safe = True
        for p in changed_paths:
            low = "/" + p.strip().replace("\\", "/").lower()
            if any(tok in low for tok in _PROXY_CONFIG_TOKENS):
                all_ui_safe = False
                break
            if not (low.endswith(_UI_CONTAINED_EXTS) or _is_test_or_doc_path(p)):
                all_ui_safe = False
                break
        if all_ui_safe:
            return "contained"
    all_layers = set(changed_layers) | set(affected_layers)
    if all_layers & _BOUNDARY_LAYERS:
        return "boundary"
    for p in affected_paths:
        low = p.lower()
        if any(tok in low for tok in _EVENT_PATH_TOKENS):
            return "boundary"
    return "internal_logic"


def _normalize_route_path(raw: str) -> str | None:
    cleaned = raw.strip().split("?", 1)[0].rstrip("/")
    if not cleaned.startswith("/") or len(cleaned) < 2:
        return None
    segs = [s.lower() for s in cleaned.split("/") if s and not s.startswith((":", "{", "$"))]
    meaningful = [s for s in segs if s not in _GENERIC_ROUTE_SEGMENTS]
    if not meaningful:
        return None
    return cleaned


def _route_resource_tokens(route: str) -> set[str]:
    segs = [s.lower() for s in route.split("/") if s and not s.startswith((":", "{", "$"))]
    return {s for s in segs if len(s) >= 3 and s not in _GENERIC_ROUTE_SEGMENTS}


def _extract_routes_and_queues(
    paths: set[str],
    source_texts: dict[str, str],
) -> tuple[list[str], dict[str, str], list[str], dict[str, str]]:
    """Extract normalized HTTP routes and queue names defined/touched in affected files."""
    routes: list[str] = []
    route_file: dict[str, str] = {}
    queues: list[str] = []
    queue_file: dict[str, str] = {}
    for p in sorted(paths):
        text = source_texts.get(p)
        if not text:
            continue
        for rx in (_ROUTE_DEF_RE, _PY_ROUTE_RE):
            for match in rx.finditer(text):
                norm = _normalize_route_path(match.group(1))
                if norm and norm not in route_file:
                    routes.append(norm)
                    route_file[norm] = p
        for match in _QUEUE_CALL_RE.finditer(text):
            qname = match.group(1).strip()
            if qname and qname not in queue_file:
                queues.append(qname)
                queue_file[qname] = p
    return routes[:12], route_file, queues[:8], queue_file


def _extract_caller_endpoints_and_queues(
    paths: list[str],
    source_texts: dict[str, str],
) -> tuple[dict[str, str], dict[str, str]]:
    """Extract outbound HTTP path literals and queue names from caller evidence files."""
    caller_routes: dict[str, str] = {}
    caller_queues: dict[str, str] = {}
    for p in paths:
        text = source_texts.get(p)
        if not text:
            continue
        for match in _CALLER_URL_PATH_RE.finditer(text):
            norm = _normalize_route_path(match.group(1))
            if norm and norm not in caller_routes:
                caller_routes[norm] = p
        for match in _QUEUE_CALL_RE.finditer(text):
            qname = match.group(1).strip()
            if qname and qname not in caller_queues:
                caller_queues[qname] = p
    return caller_routes, caller_queues


def _match_endpoints(
    target_routes: list[str],
    target_route_file: dict[str, str],
    target_queues: list[str],
    target_queue_file: dict[str, str],
    caller_routes: dict[str, str],
    caller_queues: dict[str, str],
) -> list[tuple[str, str, str]]:
    """Return matched (endpoint_or_queue, target_file, caller_file) tuples."""
    matches: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    for q in target_queues:
        if q in caller_queues and q not in seen:
            seen.add(q)
            matches.append((f"queue:{q}", target_queue_file[q], caller_queues[q]))
    for tr in target_routes:
        t_tokens = _route_resource_tokens(tr)
        if not t_tokens:
            continue
        for cr, c_file in caller_routes.items():
            c_tokens = _route_resource_tokens(cr)
            if t_tokens & c_tokens:
                if tr not in seen:
                    seen.add(tr)
                    matches.append((tr, target_route_file[tr], c_file))
                break
    return matches[:6]


def _extract_edge_evidence_map(
    doc_relationships: list[object] | None,
    doc_evidence: list[object] | None,
    doc_components: list[object] | None,
    service_by_id: dict[str, dict],
) -> dict[tuple[str, str], list[tuple[str, int | None]]]:
    """Map top-level (source_service_id, target_service_id) -> list of (path, line_start)."""
    edge_ev: dict[tuple[str, str], list[tuple[str, int | None]]] = defaultdict(list)
    if not doc_relationships or not doc_evidence:
        return edge_ev

    comp_to_svc: dict[str, str] = {}
    for c in doc_components or []:
        cid = str(getattr(c, "id", "") or "")
        sub_id = str(getattr(c, "subsystem_id", "") or "")
        if cid in service_by_id:
            comp_to_svc[cid] = cid
        elif sub_id in service_by_id:
            comp_to_svc[cid] = sub_id

    ev_by_id: dict[str, tuple[str, int | None]] = {}
    for ev in doc_evidence:
        eid = str(getattr(ev, "id", "") or "")
        epath = str(getattr(ev, "path", "") or "").strip().replace("\\", "/").lstrip("/")
        eline = getattr(ev, "line_start", None)
        if eid and epath:
            ev_by_id[eid] = (epath, eline if isinstance(eline, int) else None)

    seen: set[tuple[str, str, str]] = set()
    for rel in doc_relationships:
        raw_u = str(getattr(rel, "source", "") or "")
        raw_v = str(getattr(rel, "target", "") or "")
        u = comp_to_svc.get(raw_u, raw_u)
        v = comp_to_svc.get(raw_v, raw_v)
        if not u or not v or u == v:
            continue
        for eid in getattr(rel, "evidence_ids", None) or []:
            entry = ev_by_id.get(str(eid))
            if not entry:
                continue
            key = (u, v, entry[0])
            if key not in seen:
                seen.add(key)
                edge_ev[(u, v)].append(entry)
    return edge_ev


def _is_compose_manifest(path: str) -> bool:
    name = path.rsplit("/", 1)[-1].lower()
    return name in _COMPOSE_FILENAMES or name.startswith(("docker-compose", "compose."))


def _detect_layers(paths: list[str]) -> list[str]:
    found: list[str] = []
    for path in paths:
        low = "/" + path.strip().replace("\\", "/").lower()
        for label, tokens in _LAYER_RULES:
            if any(tok in low for tok in tokens):
                if label not in found:
                    found.append(label)
                break
    return found[:6]


def _owners_for_service(
    participants: list[dict],
    watch_path: str | None,
    file_paths: list[str],
    service_label: str,
) -> list[str]:
    names: list[str] = []
    slug_token = (
        f"@service/{re.sub(r'[^a-z0-9._-]+', '-', service_label.strip().lower()).strip('-._')}"
    )
    for p in participants:
        wps = [str(w).strip() for w in (p.get("watch_paths") or []) if w]
        if not wps:
            continue
        matched = False
        for wp in wps:
            if watch_path and (
                wp == watch_path
                or watch_path.startswith(wp + "/")
                or wp.startswith(watch_path + "/")
            ):
                matched = True
                break
            if wp.lower() == slug_token:
                matched = True
                break
            for fp in file_paths:
                if fp == wp or fp.startswith(wp + "/"):
                    matched = True
                    break
            if matched:
                break
        if matched:
            display = str(p.get("display_name") or "").strip()
            if display and display not in names:
                names.append(display)
    return names[:20]


def _summarize_service_change_text(
    *,
    label: str,
    changed_count: int,
    added_lines: int,
    removed_lines: int,
    layers: list[str],
    symbols: list[str],
    internal_direct: int,
    internal_indirect: int,
) -> str:
    layer_text = ", ".join(layers[:3]) if layers else "mã nguồn"
    parts = [
        f"Thay đổi {changed_count} file (+{added_lines}/-{removed_lines} dòng) tại {layer_text}."
    ]
    if symbols:
        parts.append(f"Thành phần mã sửa: {', '.join(symbols[:4])}.")
    if internal_direct > 0 or internal_indirect > 0:
        parts.append(
            f"Ảnh hưởng nội bộ {label}: {internal_direct} file trực tiếp"
            + (f", {internal_indirect} file gián tiếp." if internal_indirect > 0 else ".")
        )
    return " ".join(parts)[:500]


def build_service_impact_overview(
    *,
    commit_impact: dict,
    overview_components: list[dict] | None,
    overview_connections: list[dict] | None,
    doc_components: list[object] | None,
    doc_evidence: list[object] | None,
    doc_relationships: list[object] | None = None,
    source_texts: dict[str, str] | None = None,
    known_directories: list[str] | None = None,
    participants: list[dict] | None = None,
) -> dict:
    """Aggregate file-level CommitImpact into an evidence-graded service-level blast radius."""
    participants = participants or []
    sources = source_texts or {}
    changes = list(commit_impact.get("changes") or [])
    impact_obj = commit_impact.get("impact") or {}
    direct_paths = list(impact_obj.get("direct") or [])
    indirect_paths = list(impact_obj.get("indirect") or [])
    impacted_details = list(commit_impact.get("impacted_files") or [])

    architecture_ready = bool(overview_components and doc_components)
    service_defs: list[dict] = []
    if architecture_ready:
        service_defs = extract_watch_service_options(
            overview_components or [],
            doc_components or [],
            doc_evidence or [],
            known_directories or [],
        )

    # Build directory -> service index sorted by longest path first so nested services match cleanly
    dir_services: list[tuple[str, dict]] = []
    service_by_id: dict[str, dict] = {}
    for svc in service_defs:
        service_by_id[svc["id"]] = svc
        if svc.get("path_kind") == "directory" and svc.get("watch_path"):
            dir_services.append((svc["watch_path"].strip("/"), svc))
    dir_services.sort(key=lambda item: (-len(item[0]), item[0]))

    # Fallback top-level bucket map when architecture is not analyzed yet or file is unmapped
    fallback_buckets: dict[str, dict] = {}

    def _map_path_to_service(raw_path: str) -> tuple[dict, str]:
        cleaned = raw_path.strip().replace("\\", "/").strip("/")
        for prefix, svc in dir_services:
            if cleaned == prefix or cleaned.startswith(prefix + "/"):
                return svc, prefix
        # Match non-directory service labels directly (e.g. nginx/ -> nginx-load-balancer)
        parts = [seg for seg in cleaned.split("/") if seg]
        if len(parts) >= 2:
            top = parts[0]
            top_low = top.casefold()
            for svc in service_defs:
                lbl_low = svc["label"].casefold()
                if top_low == lbl_low or (len(top_low) >= 4 and top_low in lbl_low):
                    return svc, top
            if not architecture_ready:
                bid = f"dir:{top}"
                if bid not in fallback_buckets:
                    fallback_buckets[bid] = {
                        "id": bid,
                        "label": top,
                        "category": "backend",
                        "technology": "Module thư mục",
                        "watch_path": top,
                        "path_kind": "directory",
                    }
                return fallback_buckets[bid], top
        # Root-level shared files (docker-compose.yml, README.md, .github/...)
        if _SHARED_INFRA_ID not in fallback_buckets:
            fallback_buckets[_SHARED_INFRA_ID] = {
                "id": _SHARED_INFRA_ID,
                "label": _SHARED_INFRA_LABEL,
                "category": "infrastructure",
                "technology": "Shared / Root",
                "watch_path": None,
                "path_kind": "service",
            }
        return fallback_buckets[_SHARED_INFRA_ID], (parts[0] if len(parts) > 1 else "")

    changed_by_svc: dict[str, list[dict]] = defaultdict(list)
    filter_prefix_by_svc: dict[str, str] = {}
    all_svc_meta: dict[str, dict] = dict(service_by_id)

    for ch in changes:
        path = str(ch.get("path") or "")
        if not path:
            continue
        svc, prefix = _map_path_to_service(path)
        sid = svc["id"]
        all_svc_meta[sid] = svc
        changed_by_svc[sid].append(ch)
        if prefix and sid not in filter_prefix_by_svc:
            filter_prefix_by_svc[sid] = prefix

    # Group internal & cross-file impacts by owning service
    direct_by_svc: dict[str, set[str]] = defaultdict(set)
    indirect_by_svc: dict[str, set[str]] = defaultdict(set)
    for p in direct_paths:
        svc, _ = _map_path_to_service(str(p))
        direct_by_svc[svc["id"]].add(str(p))
    for p in indirect_paths:
        svc, _ = _map_path_to_service(str(p))
        indirect_by_svc[svc["id"]].add(str(p))

    # Include AST-level cross-service impacts (e.g. shared package imported by another service)
    ast_cross_reasons: dict[str, list[str]] = defaultdict(list)
    ast_cross_sources: dict[str, set[str]] = defaultdict(set)
    for det in impacted_details:
        if det.get("impact_strength") == "low":
            continue
        src_p = str(det.get("source_path") or "")
        tgt_p = str(det.get("path") or "")
        if not src_p or not tgt_p:
            continue
        src_svc, _ = _map_path_to_service(src_p)
        tgt_svc, _ = _map_path_to_service(tgt_p)
        if src_svc["id"] != tgt_svc["id"] and tgt_svc["id"] not in changed_by_svc:
            all_svc_meta[tgt_svc["id"]] = tgt_svc
            msg = f"Import/sử dụng trực tiếp mã từ {src_svc['label']}"
            if msg not in ast_cross_reasons[tgt_svc["id"]]:
                ast_cross_reasons[tgt_svc["id"]].append(msg)
            ast_cross_sources[tgt_svc["id"]].add(src_svc["label"])

    changed_ids = set(changed_by_svc.keys())

    # Precompute affected files, layers, boundary scope, and impacted routes/queues per changed svc
    changed_paths_by_svc: dict[str, list[str]] = {}
    affected_files_by_svc: dict[str, set[str]] = {}
    changed_layers_by_svc: dict[str, list[str]] = {}
    boundary_scope_by_svc: dict[str, str] = {}
    core_shared_by_svc: dict[str, bool] = {}
    cosmetic_only_by_svc: dict[str, bool] = {}
    observational_only_by_svc: dict[str, bool] = {}
    svc_routes: dict[str, tuple[list[str], dict[str, str], list[str], dict[str, str]]] = {}

    for sid, svc_changes in changed_by_svc.items():
        meta = all_svc_meta[sid]
        c_paths = [str(c.get("path") or "") for c in svc_changes if c.get("path")]
        sem_tiers = [str(c.get("semantic_impact") or "functional") for c in svc_changes]
        is_cosmetic_only = bool(sem_tiers) and all(t == "cosmetic" for t in sem_tiers)
        is_observational_only = (
            bool(sem_tiers)
            and not is_cosmetic_only
            and all(t in {"cosmetic", "observational"} for t in sem_tiers)
        )
        cosmetic_only_by_svc[sid] = is_cosmetic_only
        observational_only_by_svc[sid] = is_observational_only

        # Only propagate functional files into boundary/route matching
        active_c_paths = [
            str(c.get("path") or "")
            for c in svc_changes
            if c.get("path") and str(c.get("semantic_impact") or "functional") == "functional"
        ]
        a_paths = (
            set(active_c_paths) | direct_by_svc.get(sid, set()) | indirect_by_svc.get(sid, set())
        )
        c_layers = _detect_layers(c_paths)
        a_layers = _detect_layers(sorted(a_paths))
        if is_cosmetic_only or is_observational_only:
            b_scope = "contained"
            is_core_shared = False
            routes_info: tuple[list[str], dict[str, str], list[str], dict[str, str]] = (
                [],
                {},
                [],
                {},
            )
        else:
            b_scope = _classify_boundary_scope(
                active_c_paths or c_paths,
                a_paths,
                _detect_layers(active_c_paths or c_paths),
                a_layers,
                str(meta.get("category") or "backend"),
            )
            is_core_shared = bool(
                (set(_detect_layers(active_c_paths or c_paths)) | set(a_layers))
                & _CORE_SHARED_LAYERS
            )
            routes_info = _extract_routes_and_queues(a_paths, sources)
        changed_paths_by_svc[sid] = c_paths
        affected_files_by_svc[sid] = a_paths
        changed_layers_by_svc[sid] = c_layers
        boundary_scope_by_svc[sid] = b_scope
        core_shared_by_svc[sid] = is_core_shared
        svc_routes[sid] = routes_info

    edge_evidence = _extract_edge_evidence_map(
        doc_relationships, doc_evidence, doc_components, service_by_id
    )
    all_conn_pairs = {
        (str(c.get("from") or ""), str(c.get("to") or ""))
        for c in (overview_connections or [])
        if c.get("from") and c.get("to")
    }

    # Traverse architecture overview edges with File-to-Edge Binding & Endpoint Matching
    upstream_map: dict[str, list[tuple[str, str]]] = defaultdict(list)
    downstream_map: dict[str, list[tuple[str, str]]] = defaultdict(list)
    cross_callers: dict[str, list[tuple[str, str]]] = defaultdict(list)
    cross_deps: dict[str, list[tuple[str, str]]] = defaultdict(list)
    cross_confidence: dict[str, str] = {}
    cross_matched_endpoints: dict[str, list[str]] = defaultdict(list)
    cross_evidence_chain: dict[str, list[str]] = defaultdict(list)
    cross_evidence_paths: dict[str, list[str]] = defaultdict(list)
    graph_edges: list[dict] = []
    seen_edge_keys: set[tuple[str, str, str]] = set()
    _rank = {"high": 3, "medium": 2, "low": 1}

    def _bump_confidence(target_id: str, level: str) -> None:
        cur = cross_confidence.get(target_id)
        if cur is None or _rank[level] > _rank[cur]:
            cross_confidence[target_id] = level

    def _add_chain(target_id: str, line: str) -> None:
        cleaned = line.strip()[:260]
        if cleaned and cleaned not in cross_evidence_chain[target_id]:
            cross_evidence_chain[target_id].append(cleaned)

    def _add_matched(target_id: str, ep: str) -> None:
        if ep and ep not in cross_matched_endpoints[target_id]:
            cross_matched_endpoints[target_id].append(ep)

    def _add_ev_path(target_id: str, fpath: str) -> None:
        cleaned = fpath.strip().replace("\\", "/").lstrip("/")
        if cleaned and cleaned not in cross_evidence_paths[target_id]:
            cross_evidence_paths[target_id].append(cleaned)

    for conn in overview_connections or []:
        u = str(conn.get("from") or "")
        v = str(conn.get("to") or "")
        if not u or not v or u == v:
            continue
        if u not in service_by_id or v not in service_by_id:
            continue
        proto = str(conn.get("label") or "").strip() or "Kết nối"
        u_cat = str(service_by_id[u].get("category") or "backend")
        v_cat = str(service_by_id[v].get("category") or "backend")
        u_changed = u in changed_ids
        v_changed = v in changed_ids

        # Deduplicate bidirectional frontend <-> infrastructure (e.g. web-client <-> nginx)
        if (
            (v, u) in all_conn_pairs
            and u_cat in {"frontend", "mobile"}
            and v_cat == "infrastructure"
        ):
            continue

        ev_entries = edge_evidence.get((u, v), [])
        ev_paths = [p for p, _ in ev_entries]
        code_ev_entries = [(p, ln) for p, ln in ev_entries if not _is_compose_manifest(p)]
        edge_conf = "medium"

        if u_changed and v_changed:
            if (
                boundary_scope_by_svc.get(u) == "contained"
                and boundary_scope_by_svc.get(v) == "contained"
            ):
                continue
            rel = "changed_to_changed"
            edge_conf = (
                "high"
                if (
                    boundary_scope_by_svc.get(u) == "boundary"
                    or boundary_scope_by_svc.get(v) == "boundary"
                )
                else "medium"
            )
            upstream_map[v].append((u, proto))
            downstream_map[u].append((v, proto))
        elif v_changed and not u_changed:
            # u calls changed service v
            if boundary_scope_by_svc.get(v) == "contained":
                continue
            rel = "calls_changed"
            t_routes, t_route_file, t_queues, t_queue_file = svc_routes.get(v, ([], {}, [], {}))
            u_watch = str(service_by_id[u].get("watch_path") or "").strip("/")
            caller_scan_paths = [p for p in ev_paths if not _is_compose_manifest(p)]
            if u_watch and sources:
                for sp in sources:
                    if (
                        sp == u_watch or sp.startswith(u_watch + "/")
                    ) and sp not in caller_scan_paths:
                        caller_scan_paths.append(sp)
            c_routes, c_queues = _extract_caller_endpoints_and_queues(
                caller_scan_paths[:25], sources
            )
            matched = _match_endpoints(
                t_routes, t_route_file, t_queues, t_queue_file, c_routes, c_queues
            )
            sample_changed = (
                _short_path(changed_paths_by_svc[v][0]) if changed_paths_by_svc[v] else v
            )
            if matched:
                edge_conf = "high"
                for ep, t_file, c_file in matched:
                    _add_matched(u, ep)
                    _add_ev_path(u, c_file)
                    _add_chain(
                        u,
                        f"Khớp {ep}: {_short_path(t_file)} ({service_by_id[v]['label']}) ↔ "
                        f"{_short_path(c_file)} ({service_by_id[u]['label']})",
                    )
            elif core_shared_by_svc.get(v):
                edge_conf = "high"
                for p, _ln in code_ev_entries:
                    _add_ev_path(u, p)
                caller_ev_txt = (
                    f" qua {_short_path(code_ev_entries[0][0])}" if code_ev_entries else ""
                )
                _add_chain(
                    u,
                    f"{sample_changed} chạm tầng lõi dùng chung (Database/Auth) của "
                    f"{service_by_id[v]['label']} ← {service_by_id[u]['label']} gọi {proto}"
                    f"{caller_ev_txt}",
                )
            elif boundary_scope_by_svc.get(v) == "boundary" and code_ev_entries:
                edge_conf = "high"
                for p, _ln in code_ev_entries:
                    _add_ev_path(u, p)
                _add_chain(
                    u,
                    f"{sample_changed} chạm bề mặt giao tiếp của {service_by_id[v]['label']} ← "
                    f"{_short_path(code_ev_entries[0][0])} gọi {proto}",
                )
            else:
                edge_conf = "medium"
                _add_chain(
                    u,
                    f"Liên kết kiến trúc cấp Service: {service_by_id[u]['label']} → "
                    f"{service_by_id[v]['label']} ({proto}); chưa xác nhận khớp từng endpoint",
                )
            _bump_confidence(u, edge_conf)
            upstream_map[v].append((u, proto))
            cross_callers[u].append((service_by_id[v]["label"], proto))
        elif u_changed and not v_changed:
            # changed service u uses dependency v (DB, Queue, External, downstream service)
            if boundary_scope_by_svc.get(u) == "contained":
                continue
            rel = "used_by_changed"
            u_affected = affected_files_by_svc.get(u, set())
            u_watch = str(service_by_id[u].get("watch_path") or "").strip("/")
            # File-to-Edge Binding: check code-level evidence paths inside service u
            u_code_ev = [
                (p, ln)
                for p, ln in code_ev_entries
                if not u_watch or p == u_watch or p.startswith(u_watch + "/")
            ]
            matched_ev = [(p, ln) for p, ln in u_code_ev if p in u_affected]
            if u_code_ev:
                if matched_ev:
                    edge_conf = "high"
                    p0, ln0 = matched_ev[0]
                    loc = f"{_short_path(p0)}:{ln0}" if ln0 else _short_path(p0)
                    _add_chain(
                        v,
                        f"Bằng chứng trực tiếp tại {loc} ({service_by_id[u]['label']}) → "
                        f"{proto} → {service_by_id[v]['label']}",
                    )
                elif v_cat == "database" and core_shared_by_svc.get(u):
                    edge_conf = "high"
                    sample_changed = (
                        _short_path(changed_paths_by_svc[u][0]) if changed_paths_by_svc[u] else u
                    )
                    _add_chain(
                        v,
                        f"{sample_changed} sửa tầng Database/Dữ liệu của "
                        f"{service_by_id[u]['label']} dùng {service_by_id[v]['label']}",
                    )
                else:
                    # Prune false-positive dependency whose code evidence file was NOT touched!
                    continue
            else:
                # Edge only came from docker-compose/manifest (no code-file evidence)
                if v_cat == "database" and core_shared_by_svc.get(u):
                    edge_conf = "high"
                    sample_changed = (
                        _short_path(changed_paths_by_svc[u][0]) if changed_paths_by_svc[u] else u
                    )
                    _add_chain(
                        v,
                        f"{sample_changed} sửa tầng Database của {service_by_id[u]['label']} "
                        f"kết nối {service_by_id[v]['label']} ({proto})",
                    )
                elif v_cat == "external":
                    continue
                elif boundary_scope_by_svc.get(u) == "boundary":
                    edge_conf = "medium"
                    _add_chain(
                        v,
                        f"Liên kết cấu hình kiến trúc: {service_by_id[u]['label']} → "
                        f"{service_by_id[v]['label']} ({proto})",
                    )
                else:
                    continue
            _bump_confidence(v, edge_conf)
            downstream_map[u].append((v, proto))
            cross_deps[v].append((service_by_id[u]["label"], proto))
        else:
            continue
        ekey = (u, v, rel)
        if ekey not in seen_edge_keys:
            seen_edge_keys.add(ekey)
            graph_edges.append(
                {
                    "id": f"se:{u}->{v}",
                    "source": u,
                    "target": v,
                    "protocol": proto[:60],
                    "relation": rel,
                    "confidence": edge_conf,
                }
            )

    # Also add synthetic cross-service AST edges when not already present from architecture
    for tgt_id, src_labels in ast_cross_sources.items():
        _bump_confidence(tgt_id, "high")
        for cid in changed_ids:
            if all_svc_meta[cid]["label"] in src_labels:
                _add_chain(
                    tgt_id,
                    f"Import mã nguồn trực tiếp qua AST từ {all_svc_meta[cid]['label']}",
                )
                ekey = (tgt_id, cid, "calls_changed")
                if ekey not in seen_edge_keys and tgt_id in all_svc_meta:
                    seen_edge_keys.add(ekey)
                    graph_edges.append(
                        {
                            "id": f"se:{tgt_id}->{cid}",
                            "source": tgt_id,
                            "target": cid,
                            "protocol": "Import mã nguồn",
                            "relation": "calls_changed",
                            "confidence": "high",
                        }
                    )

    # Assemble changed_services
    changed_services: list[dict] = []
    for sid, svc_changes in changed_by_svc.items():
        meta = all_svc_meta[sid]
        paths = changed_paths_by_svc[sid]
        added_f = sum(1 for c in svc_changes if c.get("change") == "added")
        mod_f = sum(1 for c in svc_changes if c.get("change") == "modified")
        del_f = sum(1 for c in svc_changes if c.get("change") == "deleted")
        add_l = sum(int(c.get("added_lines") or 0) for c in svc_changes)
        rem_l = sum(int(c.get("removed_lines") or 0) for c in svc_changes)
        layers = changed_layers_by_svc[sid]
        symbols: list[str] = []
        for c in svc_changes:
            for sym in c.get("changed_symbols") or []:
                name = str(sym.get("name") or "").strip()
                if name and name not in symbols:
                    symbols.append(name)
        internal_direct = len(direct_by_svc.get(sid, set()))
        internal_indirect = len(indirect_by_svc.get(sid, set()))
        owners = _owners_for_service(participants, meta.get("watch_path"), paths, meta["label"])

        up_labels = list(
            dict.fromkeys(
                f"{service_by_id[uid]['label']} ({proto})"
                for uid, proto in upstream_map.get(sid, [])
                if uid in service_by_id
            )
        )
        down_labels = list(
            dict.fromkeys(
                f"{service_by_id[did]['label']} ({proto})"
                for did, proto in downstream_map.get(sid, [])
                if did in service_by_id
            )
        )
        routes_list, _, queues_list, _ = svc_routes.get(sid, ([], {}, [], {}))
        impacted_eps = routes_list[:8] + [f"queue:{q}" for q in queues_list[:4]]
        is_cosmetic_svc = cosmetic_only_by_svc.get(sid, False)
        is_obs_svc = observational_only_by_svc.get(sid, False)
        if is_cosmetic_svc:
            reasons = [
                str(c.get("semantic_reason")) for c in svc_changes if c.get("semantic_reason")
            ]
            reason_note = (
                reasons[0] if reasons else "dòng trống, khoảng trắng, comment hoặc định dạng"
            )
            summary_text = (
                f"Thay đổi {len(paths)} file (+{add_l}/−{rem_l} dòng) nhưng chỉ là thay đổi "
                f"hình thức ({reason_note}) — không làm thay đổi logic thực thi "
                "hay lan truyền ảnh hưởng."
            )
        elif is_obs_svc:
            summary_text = (
                f"Thay đổi {len(paths)} file (+{add_l}/−{rem_l} dòng) chỉ thêm/sửa câu lệnh "
                "log/debug (tác động thấp, không thay đổi hợp đồng API/DB)."
            )
        else:
            summary_text = _summarize_service_change_text(
                label=meta["label"],
                changed_count=len(paths),
                added_lines=add_l,
                removed_lines=rem_l,
                layers=layers,
                symbols=symbols,
                internal_direct=internal_direct,
                internal_indirect=internal_indirect,
            )
        changed_services.append(
            {
                "id": sid,
                "label": meta["label"][:160],
                "category": str(meta.get("category") or "backend")[:40],
                "technology": str(meta.get("technology") or "")[:120],
                "watch_path": meta.get("watch_path"),
                "filter_prefix": filter_prefix_by_svc.get(sid, meta.get("watch_path") or "")[:240],
                "changed_file_count": len(paths),
                "added_files": added_f,
                "modified_files": mod_f,
                "deleted_files": del_f,
                "added_lines": add_l,
                "removed_lines": rem_l,
                "touched_layers": layers,
                "changed_symbols": symbols[:16],
                "changed_files": paths[:40],
                "internal_direct_count": internal_direct,
                "internal_indirect_count": internal_indirect,
                "boundary_scope": boundary_scope_by_svc[sid],
                "cosmetic_only": is_cosmetic_svc,
                "observational_only": is_obs_svc,
                "impacted_endpoints": impacted_eps[:12],
                "what_changed_summary": summary_text,
                "upstream_callers": up_labels[:20],
                "downstream_dependencies": down_labels[:20],
                "owner_names": owners,
            }
        )

    changed_services.sort(
        key=lambda item: (
            1 if item["id"] == _SHARED_INFRA_ID else 0,
            -item["changed_file_count"],
            item["label"].casefold(),
        )
    )

    # Assemble cross_service_impacts (high confidence first, callers before dependencies)
    cross_service_impacts: list[dict] = []
    cross_ids = (
        set(cross_callers.keys()) | set(cross_deps.keys()) | set(ast_cross_reasons.keys())
    ) - changed_ids
    for cid in cross_ids:
        meta = all_svc_meta.get(cid)
        if not meta:
            continue
        is_caller = cid in cross_callers or cid in ast_cross_reasons
        role = "caller" if is_caller else "dependency"
        reasons: list[str] = []
        related_changed: list[str] = []
        for target_lbl, proto in cross_callers.get(cid, []):
            msg = f"Gọi {proto} vào {target_lbl} vừa thay đổi"
            if msg not in reasons:
                reasons.append(msg)
            if target_lbl not in related_changed:
                related_changed.append(target_lbl)
        for msg in ast_cross_reasons.get(cid, []):
            if msg not in reasons:
                reasons.append(msg)
        for src_lbl in sorted(ast_cross_sources.get(cid, set())):
            if src_lbl not in related_changed:
                related_changed.append(src_lbl)
        for src_lbl, proto in cross_deps.get(cid, []):
            msg = f"Được {src_lbl} sử dụng qua {proto}"
            if msg not in reasons:
                reasons.append(msg)
            if src_lbl not in related_changed:
                related_changed.append(src_lbl)

        owners = _owners_for_service(
            participants,
            meta.get("watch_path"),
            list(direct_by_svc.get(cid, set()) | indirect_by_svc.get(cid, set())),
            meta["label"],
        )
        cross_service_impacts.append(
            {
                "id": cid,
                "label": meta["label"][:160],
                "category": str(meta.get("category") or "backend")[:40],
                "technology": str(meta.get("technology") or "")[:120],
                "watch_path": meta.get("watch_path"),
                "role": role,
                "confidence": cross_confidence.get(cid, "medium"),
                "reasons": reasons[:12],
                "matched_endpoints": cross_matched_endpoints.get(cid, [])[:10],
                "evidence_chain": cross_evidence_chain.get(cid, [])[:8],
                "evidence_paths": cross_evidence_paths.get(cid, [])[:12],
                "related_changed_services": related_changed[:16],
                "owner_names": owners,
            }
        )

    cross_service_impacts.sort(
        key=lambda item: (
            0 if item["confidence"] == "high" else (1 if item["confidence"] == "medium" else 2),
            0 if item["role"] == "caller" else 1,
            item["label"].casefold(),
        )
    )

    # Assemble blast-radius graph_nodes
    graph_nodes: list[dict] = []
    for item in changed_services:
        graph_nodes.append(
            {
                "id": item["id"],
                "label": item["label"],
                "category": item["category"],
                "technology": item["technology"],
                "status": "changed",
                "changed_file_count": item["changed_file_count"],
                "direct_impact_count": item["internal_direct_count"],
                "indirect_impact_count": item["internal_indirect_count"],
                "watch_path": item["watch_path"],
                "owner_names": item["owner_names"],
            }
        )
    for item in cross_service_impacts:
        graph_nodes.append(
            {
                "id": item["id"],
                "label": item["label"],
                "category": item["category"],
                "technology": item["technology"],
                "status": item["role"],
                "changed_file_count": 0,
                "direct_impact_count": len(direct_by_svc.get(item["id"], set())),
                "indirect_impact_count": len(indirect_by_svc.get(item["id"], set())),
                "watch_path": item["watch_path"],
                "owner_names": item["owner_names"],
            }
        )

    # Assemble unaffected_services
    involved_ids = changed_ids | cross_ids
    unaffected_services: list[dict] = []
    for svc in service_defs:
        if svc["id"] in involved_ids:
            continue
        owners = _owners_for_service(participants, svc.get("watch_path"), [], svc["label"])
        unaffected_services.append(
            {
                "id": svc["id"],
                "label": svc["label"][:160],
                "category": str(svc.get("category") or "backend")[:40],
                "technology": str(svc.get("technology") or "")[:120],
                "owner_names": owners,
            }
        )

    limitations: list[str] = []
    if not architecture_ready:
        limitations.append(
            "Dự án chưa có sơ đồ kiến trúc đã phân tích; danh sách đang gom theo thư mục gốc "
            "và chưa suy luận được mũi tên gọi liên service (hãy mở tab Kiến trúc để phân tích)."
        )
    if any(item["id"] == _SHARED_INFRA_ID for item in changed_services):
        limitations.append(
            "Commit có chạm file cấu hình/hạ tầng chung ở thư mục gốc — có thể tác động nhiều "
            "service."
        )

    context_basis = {
        "target": commit_impact.get("target"),
        "base": commit_impact.get("base"),
        "changed": [
            {
                "id": s["id"],
                "files": s["changed_files"][:20],
                "symbols": s["changed_symbols"][:12],
                "layers": s["touched_layers"],
            }
            for s in changed_services
        ],
        "cross": [
            {"id": c["id"], "role": c["role"], "reasons": c["reasons"][:6]}
            for c in cross_service_impacts
        ],
    }
    context_hash = hashlib.sha256(
        json.dumps(context_basis, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8"
        )
    ).hexdigest()

    return {
        "schema_version": "1.0.0",
        "target_commit": commit_impact.get("target"),
        "base_commit": commit_impact.get("base"),
        "architecture_ready": architecture_ready,
        "context_hash": context_hash,
        "changed_services": changed_services,
        "cross_service_impacts": cross_service_impacts,
        "unaffected_services": unaffected_services,
        "graph_nodes": graph_nodes,
        "graph_edges": graph_edges,
        "limitations": limitations,
        "ai_summary": None,
        "service_ai_explanations": {},
    }


def _json_utf8_bytes(payload: dict) -> int:
    return len(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def _diff_excerpts_by_path(
    commit_impact: dict, *, max_lines: int = 8, max_chars: int = 150
) -> dict:
    diff_by_path: dict[str, list[str]] = {}
    for ch in commit_impact.get("changes") or []:
        path = str(ch.get("path") or "")
        excerpts: list[str] = []
        for line in (ch.get("diff_excerpt") or [])[: max_lines + 4]:
            text_line = str(line)
            if text_line and not contains_recognized_secret(text_line):
                excerpts.append(text_line[:max_chars])
        if path and excerpts:
            diff_by_path[path] = excerpts[:max_lines]
    return diff_by_path


def build_single_service_ai_packet(
    overview: dict,
    commit_impact: dict,
    service_id: str,
    *,
    commit_message: str = "",
    max_user_bytes: int = 4200,
) -> tuple[dict, str]:
    """Build a tightly byte-bounded evidence packet for deep AI explanation of ONE service.

    Guarantees serialized UTF-8 byte size stays <= max_user_bytes so NVIDIA NIM calls
    never hit provider_budget even when no local tokenizer is attached (8,192-byte cap).
    """
    changed_by_id = {s["id"]: s for s in (overview.get("changed_services") or [])}
    cross_by_id = {c["id"]: c for c in (overview.get("cross_service_impacts") or [])}
    diff_by_path = _diff_excerpts_by_path(commit_impact, max_lines=6, max_chars=140)
    safe_msg = (
        commit_message[:180]
        if commit_message and not contains_recognized_secret(commit_message)
        else ""
    )

    if service_id in changed_by_id:
        svc = changed_by_id[service_id]
        service_label = str(svc["label"])
        sample_diffs = [
            {"file": fp, "diff": diff_by_path[fp]}
            for fp in (svc.get("changed_files") or [])[:4]
            if fp in diff_by_path
        ]
        packet: dict = {
            "commit": str(overview["target_commit"])[:12],
            "commit_message": safe_msg,
            "service_label": service_label,
            "role": "changed",
            "category": svc.get("category", ""),
            "technology": svc.get("technology", ""),
            "boundary_scope": svc.get("boundary_scope", "boundary"),
            "cosmetic_only": bool(svc.get("cosmetic_only", False)),
            "observational_only": bool(svc.get("observational_only", False)),
            "impacted_endpoints": (svc.get("impacted_endpoints") or [])[:6],
            "changed_file_count": svc.get("changed_file_count", 0),
            "added_lines": svc.get("added_lines", 0),
            "removed_lines": svc.get("removed_lines", 0),
            "touched_layers": (svc.get("touched_layers") or [])[:6],
            "changed_symbols": (svc.get("changed_symbols") or [])[:10],
            "changed_files": (svc.get("changed_files") or [])[:10],
            "internal_direct_count": svc.get("internal_direct_count", 0),
            "internal_indirect_count": svc.get("internal_indirect_count", 0),
            "upstream_callers": (svc.get("upstream_callers") or [])[:8],
            "downstream_dependencies": (svc.get("downstream_dependencies") or [])[:8],
            "owners": (svc.get("owner_names") or [])[:6],
            "static_summary": svc.get("what_changed_summary", "")[:300],
            "sample_diffs": sample_diffs,
        }
    elif service_id in cross_by_id:
        item = cross_by_id[service_id]
        service_label = str(item["label"])
        related_labels = set(item.get("related_changed_services") or [])
        related_changes = []
        sample_diffs = []
        for svc in overview.get("changed_services") or []:
            if svc["label"] in related_labels:
                related_changes.append(
                    {
                        "service_label": svc["label"],
                        "touched_layers": (svc.get("touched_layers") or [])[:4],
                        "changed_files": (svc.get("changed_files") or [])[:4],
                        "summary": svc.get("what_changed_summary", "")[:220],
                    }
                )
                for fp in (svc.get("changed_files") or [])[:2]:
                    if fp in diff_by_path and len(sample_diffs) < 3:
                        sample_diffs.append({"file": fp, "diff": diff_by_path[fp][:4]})
        packet = {
            "commit": str(overview["target_commit"])[:12],
            "commit_message": safe_msg,
            "service_label": service_label,
            "role": item.get("role", "caller"),
            "confidence": item.get("confidence", "medium"),
            "category": item.get("category", ""),
            "technology": item.get("technology", ""),
            "reasons": (item.get("reasons") or [])[:6],
            "matched_endpoints": (item.get("matched_endpoints") or [])[:6],
            "evidence_chain": (item.get("evidence_chain") or [])[:4],
            "related_changed_services": (item.get("related_changed_services") or [])[:6],
            "owners": (item.get("owner_names") or [])[:6],
            "related_changes": related_changes[:4],
            "sample_diffs": sample_diffs,
        }
    else:
        raise ValueError("service_not_found")

    # Progressive byte-budget trimming so serialized packet NEVER exceeds max_user_bytes
    while _json_utf8_bytes(packet) > max_user_bytes and packet.get("sample_diffs"):
        longest = max(packet["sample_diffs"], key=lambda d: len(d.get("diff") or []))
        if len(longest.get("diff") or []) > 2:
            longest["diff"] = longest["diff"][:-1]
        else:
            packet["sample_diffs"].pop()

    if _json_utf8_bytes(packet) > max_user_bytes:
        packet["sample_diffs"] = []
    if _json_utf8_bytes(packet) > max_user_bytes and "changed_files" in packet:
        packet["changed_files"] = packet["changed_files"][:4]
    if _json_utf8_bytes(packet) > max_user_bytes and "changed_symbols" in packet:
        packet["changed_symbols"] = packet["changed_symbols"][:4]
    if _json_utf8_bytes(packet) > max_user_bytes and "related_changes" in packet:
        packet["related_changes"] = packet["related_changes"][:2]
    if _json_utf8_bytes(packet) > max_user_bytes:
        packet["commit_message"] = packet.get("commit_message", "")[:80]

    return packet, service_label


def validate_single_service_ai_payload(
    raw: dict,
    *,
    service_id: str,
    service_label: str,
    target_commit: str,
    base_commit: str | None,
    provider: str,
    model: str,
    created_at: str,
    ai_request_id: str | None = None,
) -> dict:
    """Validate Tier-2 AI JSON output for a single service deep explanation."""
    if not isinstance(raw, dict):
        raise ValueError("invalid_ai_output")

    def _clean_text(val: object, max_len: int, default: str = "") -> str:
        return sanitize_service_ai_text(val, max_len, default)

    headline = _clean_text(raw.get("headline"), 320)
    what_changed = _clean_text(raw.get("what_changed"), 700)
    impact_detail = _clean_text(raw.get("impact_detail"), 800)
    if len(headline) < 4 or len(what_changed) < 4 or len(impact_detail) < 4:
        raise ValueError("invalid_ai_output")

    risk_raw = str(raw.get("overall_risk") or "medium").strip().lower()
    overall_risk = risk_raw if risk_raw in {"high", "medium", "low"} else "medium"
    who_should_care = _clean_text(raw.get("who_should_care"), 320)

    checks: list[str] = []
    for item in raw.get("recommended_checks") or []:
        cleaned = _clean_text(item, 320)
        if len(cleaned) >= 4 and cleaned not in checks:
            checks.append(cleaned)

    limitations: list[str] = []
    for lim in raw.get("limitations") or []:
        cleaned = _clean_text(lim, 320)
        if len(cleaned) >= 4 and cleaned not in limitations:
            limitations.append(cleaned)
    if not limitations:
        limitations.append(
            "Giải thích dựa trên phân tích tĩnh & sơ đồ kiến trúc hiện có, không thay thế kiểm thử."
        )

    return {
        "schema_version": "1.0.0",
        "target_commit": target_commit,
        "base_commit": base_commit,
        "service_id": service_id,
        "service_label": service_label,
        "provider": provider[:80],
        "model": model[:120],
        "created_at": created_at,
        "ai_request_id": ai_request_id,
        "overall_risk": overall_risk,
        "headline": headline,
        "what_changed": what_changed,
        "impact_detail": impact_detail,
        "who_should_care": who_should_care,
        "recommended_checks": checks[:6],
        "limitations": limitations[:4],
    }


def build_service_overview_ai_packet(
    overview: dict,
    commit_impact: dict,
    *,
    commit_message: str = "",
) -> tuple[dict, set[str]]:
    """Build a bounded, secret-scrubbed evidence packet for Tier-2 AI service summary."""
    diff_by_path: dict[str, list[str]] = {}
    for ch in commit_impact.get("changes") or []:
        path = str(ch.get("path") or "")
        excerpts: list[str] = []
        for line in (ch.get("diff_excerpt") or [])[:12]:
            text_line = str(line)
            if text_line and not contains_recognized_secret(text_line):
                excerpts.append(text_line[:180])
        if path and excerpts:
            diff_by_path[path] = excerpts[:8]

    allowed_labels: set[str] = set()
    changed_packets = []
    for svc in (overview.get("changed_services") or [])[:12]:
        allowed_labels.add(svc["label"])
        sample_diffs = []
        for fpath in (svc.get("changed_files") or [])[:4]:
            if fpath in diff_by_path:
                sample_diffs.append({"file": fpath, "diff": diff_by_path[fpath]})
        changed_packets.append(
            {
                "service_label": svc["label"],
                "category": svc["category"],
                "technology": svc["technology"],
                "changed_file_count": svc["changed_file_count"],
                "added_lines": svc["added_lines"],
                "removed_lines": svc["removed_lines"],
                "touched_layers": svc["touched_layers"],
                "changed_symbols": svc["changed_symbols"][:10],
                "changed_files": svc["changed_files"][:10],
                "internal_direct_count": svc["internal_direct_count"],
                "internal_indirect_count": svc["internal_indirect_count"],
                "upstream_callers": svc["upstream_callers"][:8],
                "downstream_dependencies": svc["downstream_dependencies"][:8],
                "owners": svc["owner_names"][:6],
                "sample_diffs": sample_diffs,
            }
        )

    cross_packets = []
    for item in (overview.get("cross_service_impacts") or [])[:12]:
        allowed_labels.add(item["label"])
        cross_packets.append(
            {
                "service_label": item["label"],
                "category": item["category"],
                "role": item["role"],
                "reasons": item["reasons"][:4],
                "owners": item["owner_names"][:6],
            }
        )

    safe_msg = (
        commit_message[:220]
        if commit_message and not contains_recognized_secret(commit_message)
        else ""
    )
    packet = {
        "target_commit": overview["target_commit"],
        "base_commit": overview.get("base_commit"),
        "commit_message": safe_msg,
        "changed_services": changed_packets,
        "cross_service_impacts": cross_packets,
        "unaffected_service_count": len(overview.get("unaffected_services") or []),
    }
    # Keep aggregate overview packet safely under 4,000 UTF-8 bytes as well
    max_bytes = 4000
    while _json_utf8_bytes(packet) > max_bytes:
        trimmed = False
        for cp in packet["changed_services"]:
            if cp.get("sample_diffs"):
                cp["sample_diffs"].pop()
                trimmed = True
                break
        if not trimmed:
            for cp in packet["changed_services"]:
                if len(cp.get("changed_files") or []) > 2:
                    cp["changed_files"] = cp["changed_files"][:2]
                    cp["changed_symbols"] = cp["changed_symbols"][:3]
                    trimmed = True
            if not trimmed:
                break
    return packet, allowed_labels


def validate_service_overview_ai_payload(
    raw: dict,
    allowed_labels: set[str],
    *,
    target_commit: str,
    base_commit: str | None,
    provider: str,
    model: str,
    created_at: str,
    ai_request_id: str | None = None,
) -> dict:
    """Validate Tier-2 AI JSON output and filter out any hallucinated service names."""
    if not isinstance(raw, dict):
        raise ValueError("invalid_ai_output")

    def _clean_text(val: object, max_len: int, default: str = "") -> str:
        return sanitize_service_ai_text(val, max_len, default)

    headline = _clean_text(raw.get("headline"), 320)
    if len(headline) < 4:
        raise ValueError("invalid_ai_output")

    risk_raw = str(raw.get("overall_risk") or "medium").strip().lower()
    overall_risk = risk_raw if risk_raw in {"high", "medium", "low"} else "medium"
    risk_reason = _clean_text(
        raw.get("risk_reason"),
        480,
        "Đánh giá dựa trên phạm vi service bị sửa và các kết nối liên service đã phát hiện.",
    )

    allowed_folded = {lbl.casefold(): lbl for lbl in allowed_labels}
    summaries: list[dict] = []
    seen_labels: set[str] = set()
    for item in raw.get("service_summaries") or []:
        if not isinstance(item, dict):
            continue
        raw_lbl = str(item.get("service_label") or "").strip()
        canonical = allowed_folded.get(raw_lbl.casefold())
        if not canonical or canonical in seen_labels:
            continue
        what_changed = _clean_text(item.get("what_changed"), 500)
        impact_summary = _clean_text(item.get("impact_summary"), 500)
        who_should_care = _clean_text(item.get("who_should_care"), 300)
        if len(what_changed) < 4 or len(impact_summary) < 4:
            continue
        seen_labels.add(canonical)
        summaries.append(
            {
                "service_label": canonical,
                "what_changed": what_changed,
                "impact_summary": impact_summary,
                "who_should_care": who_should_care,
            }
        )

    checks: list[str] = []
    for c in raw.get("recommended_checks") or []:
        cleaned = _clean_text(c, 320)
        if len(cleaned) >= 4 and cleaned not in checks:
            checks.append(cleaned)

    limitations: list[str] = []
    for lim in raw.get("limitations") or []:
        cleaned = _clean_text(lim, 320)
        if len(cleaned) >= 4 and cleaned not in limitations:
            limitations.append(cleaned)
    if not limitations:
        limitations.append(
            "Bản tóm tắt AI dựa trên phân tích tĩnh & sơ đồ kiến trúc hiện có, không thay thế "
            "kiểm thử thực tế."
        )

    return {
        "schema_version": "1.0.0",
        "target_commit": target_commit,
        "base_commit": base_commit,
        "provider": provider[:80],
        "model": model[:120],
        "created_at": created_at,
        "ai_request_id": ai_request_id,
        "headline": headline,
        "overall_risk": overall_risk,
        "risk_reason": risk_reason,
        "service_summaries": summaries[:20],
        "recommended_checks": checks[:8],
        "limitations": limitations[:6],
    }
