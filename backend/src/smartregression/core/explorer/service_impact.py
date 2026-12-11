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
    known_directories: list[str] | None = None,
    participants: list[dict] | None = None,
) -> dict:
    """Aggregate file-level CommitImpact into a deterministic service-level blast radius."""
    participants = participants or []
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

    # Traverse architecture overview edges for cross-service blast radius
    # Map changed service -> upstream callers / downstream dependencies
    upstream_map: dict[str, list[tuple[str, str]]] = defaultdict(list)
    downstream_map: dict[str, list[tuple[str, str]]] = defaultdict(list)
    cross_callers: dict[str, list[tuple[str, str]]] = defaultdict(list)
    cross_deps: dict[str, list[tuple[str, str]]] = defaultdict(list)
    graph_edges: list[dict] = []
    seen_edge_keys: set[tuple[str, str, str]] = set()

    for conn in overview_connections or []:
        u = str(conn.get("from") or "")
        v = str(conn.get("to") or "")
        if not u or not v or u == v:
            continue
        if u not in service_by_id or v not in service_by_id:
            continue
        proto = str(conn.get("label") or "").strip() or "Kết nối"
        u_changed = u in changed_ids
        v_changed = v in changed_ids
        if u_changed and v_changed:
            rel = "changed_to_changed"
            upstream_map[v].append((u, proto))
            downstream_map[u].append((v, proto))
        elif v_changed and not u_changed:
            rel = "calls_changed"
            upstream_map[v].append((u, proto))
            cross_callers[u].append((service_by_id[v]["label"], proto))
        elif u_changed and not v_changed:
            rel = "used_by_changed"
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
                }
            )

    # Also add synthetic cross-service AST edges when not already present from architecture
    for tgt_id, src_labels in ast_cross_sources.items():
        for cid in changed_ids:
            if all_svc_meta[cid]["label"] in src_labels:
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
                        }
                    )

    # Assemble changed_services
    changed_services: list[dict] = []
    for sid, svc_changes in changed_by_svc.items():
        meta = all_svc_meta[sid]
        paths = [str(c.get("path") or "") for c in svc_changes if c.get("path")]
        added_f = sum(1 for c in svc_changes if c.get("change") == "added")
        mod_f = sum(1 for c in svc_changes if c.get("change") == "modified")
        del_f = sum(1 for c in svc_changes if c.get("change") == "deleted")
        add_l = sum(int(c.get("added_lines") or 0) for c in svc_changes)
        rem_l = sum(int(c.get("removed_lines") or 0) for c in svc_changes)
        layers = _detect_layers(paths)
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
                "what_changed_summary": _summarize_service_change_text(
                    label=meta["label"],
                    changed_count=len(paths),
                    added_lines=add_l,
                    removed_lines=rem_l,
                    layers=layers,
                    symbols=symbols,
                    internal_direct=internal_direct,
                    internal_indirect=internal_indirect,
                ),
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

    # Assemble cross_service_impacts (callers first, then downstream dependencies)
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
                "reasons": reasons[:12],
                "related_changed_services": related_changed[:16],
                "owner_names": owners,
            }
        )

    cross_service_impacts.sort(
        key=lambda item: (0 if item["role"] == "caller" else 1, item["label"].casefold())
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
        text = re.sub(r"\s+", " ", str(val or "").strip())
        if not text or not safe_output(text):
            return default
        return text[:max_len]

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
