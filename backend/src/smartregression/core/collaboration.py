"""Pure collaboration domain logic: GitHub profile parsing, attribution, digests & matching.

Never imports FastAPI, SQLAlchemy or HTTP clients; all repository text is untrusted data.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlsplit

from smartregression.core.explorer.assistant_policy import safe_output
from smartregression.core.git.snapshots import validate_snapshot_paths


@dataclass(frozen=True)
class ProjectAccess:
    project_id: str
    owner_id: str
    actor_id: str
    role: Literal["owner", "member"]


_GITHUB_LOGIN_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
_AVATAR_PREFIX = "https://avatars.githubusercontent.com/"
_IGNORED_WATCH_SEGMENTS = frozenset(
    {
        "node_modules",
        "__pycache__",
        "dist",
        "build",
        "target",
        "venv",
        "vendor",
        "coverage",
        "htmlcov",
        "var",
        "tmp",
    }
)


def extract_watch_scope_options(
    entries: list[object],
    *,
    max_depth: int = 4,
    limit: int = 250,
) -> list[dict]:
    """Extract clean, bounded directory/module options from a repository tree for dropdown UI."""
    dir_counts: dict[str, int] = defaultdict(int)
    known_dirs: set[str] = set()

    def _is_ignored(parts: list[str]) -> bool:
        for seg in parts:
            low = seg.lower()
            if low in _IGNORED_WATCH_SEGMENTS:
                return True
            if seg.startswith(".") and low != ".github":
                return True
        return False

    for raw in entries:
        if isinstance(raw, str):
            path, kind = raw, "file"
        elif isinstance(raw, dict):
            path = str(raw.get("path") or "")
            kind = str(raw.get("kind") or "file")
        else:
            path = str(getattr(raw, "path", "") or "")
            kind = str(getattr(raw, "kind", "file") or "file")
        cleaned = path.strip().replace("\\", "/").strip("/")
        if not cleaned or len(cleaned) > 240:
            continue
        parts = [p for p in cleaned.split("/") if p]
        if not parts or _is_ignored(parts):
            continue
        if kind == "directory":
            if len(parts) <= max_depth:
                known_dirs.add("/".join(parts))
            continue
        # Count each file toward all ancestor directories up to max_depth
        max_parent = min(len(parts) - 1, max_depth)
        for depth in range(1, max_parent + 1):
            ancestor = "/".join(parts[:depth])
            dir_counts[ancestor] += 1
            known_dirs.add(ancestor)

    candidates: list[dict] = []
    for directory in known_dirs:
        count = dir_counts.get(directory, 0)
        if count <= 0:
            continue
        try:
            validate_snapshot_paths([directory])
        except ValueError:
            continue
        parts = directory.split("/")
        candidates.append(
            {
                "path": directory,
                "label": parts[-1],
                "group": parts[0],
                "file_count": count,
                "depth": len(parts),
            }
        )

    # If a very large repository has > limit folders, keep shallower/larger modules first
    if len(candidates) > limit:
        candidates.sort(key=lambda item: (item["depth"], -item["file_count"], item["path"]))
        candidates = candidates[:limit]

    candidates.sort(key=lambda item: (item["group"].casefold(), item["path"].casefold()))
    return candidates


_ROOT_SHARED_FILES = frozenset(
    {
        "docker-compose.yml",
        "docker-compose.yaml",
        "compose.yml",
        "compose.yaml",
        "makefile",
        "readme.md",
        ".env",
        ".env.example",
    }
)
_GENERIC_CODE_SUBDIRS = frozenset(
    {"src", "app", "lib", "cmd", "pkg", "internal", "pages", "components", "routes", "controllers"}
)
_SERVICE_SLUG_RE = re.compile(r"[^a-z0-9._-]+")
_SERVICE_CATEGORY_ORDER = {
    "frontend": 0,
    "mobile": 0,
    "infrastructure": 1,
    "backend": 2,
    "worker": 2,
    "database": 3,
    "messaging": 4,
    "external": 5,
    "security": 6,
}


def _service_watch_token(label: str) -> str:
    slug = _SERVICE_SLUG_RE.sub("-", label.strip().casefold()).strip("-._")
    if not slug:
        slug = "component"
    return f"@service/{slug[:180]}"


def extract_watch_service_options(
    overview_components: list[dict],
    doc_components: list[object],
    doc_evidence: list[object],
    known_directories: list[str],
) -> list[dict]:
    """Build service/component watch options matching the rendered overview diagram 1:1."""
    by_id = {getattr(c, "id", ""): c for c in doc_components}
    evidence_paths = {getattr(e, "id", ""): str(getattr(e, "path", "") or "") for e in doc_evidence}
    known_dir_set = {d.strip("/") for d in known_directories if d}
    known_by_leaf: dict[str, list[str]] = defaultdict(list)
    for d in sorted(known_dir_set, key=lambda s: (s.count("/"), len(s), s)):
        leaf = d.split("/")[-1].casefold()
        known_by_leaf[leaf].append(d)

    def _resolve_dir_from_evidence(ev_ids: list[str], label: str) -> str | None:
        folder_candidates: list[str] = []
        for eid in ev_ids:
            raw_path = evidence_paths.get(eid, "").strip().replace("\\", "/").strip("/")
            if not raw_path or "/" not in raw_path:
                continue
            if raw_path.casefold() in _ROOT_SHARED_FILES:
                continue
            parts = raw_path.split("/")[:-1]
            while len(parts) > 1 and parts[-1].casefold() in _GENERIC_CODE_SUBDIRS:
                parts.pop()
            if not parts:
                continue
            candidate = "/".join(parts)
            # Walk up until we hit a known directory option if available
            while candidate and known_dir_set and candidate not in known_dir_set:
                if "/" not in candidate:
                    break
                candidate = candidate.rsplit("/", 1)[0]
            if candidate and (not known_dir_set or candidate in known_dir_set):
                folder_candidates.append(candidate)

        label_key = label.strip().casefold()
        # Prefer a folder whose leaf name matches the component label directly
        for cand in folder_candidates:
            if cand.split("/")[-1].casefold() == label_key:
                return cand
        if folder_candidates:
            return min(folder_candidates, key=lambda s: (s.count("/"), len(s), s))
        # Fallback: exact leaf match in known directories (e.g. `course-service` or `src/cart`)
        matched_dirs = known_by_leaf.get(label_key)
        if matched_dirs and len(matched_dirs) == 1:
            return matched_dirs[0]
        return None

    items: list[dict] = []
    seen_ids: set[str] = set()
    used_watch_paths: set[str] = set()
    for comp in overview_components:
        cid = str(comp.get("id") or "").strip()
        label = str(comp.get("label") or "").strip()
        if not cid or not label or cid in seen_ids:
            continue
        seen_ids.add(cid)
        doc_node = by_id.get(cid)
        category = str(getattr(doc_node, "category", None) or comp.get("type") or "backend")
        technology = str(getattr(doc_node, "technology", None) or comp.get("sublabel") or "")
        ev_ids = list(getattr(doc_node, "evidence_ids", None) or [])

        resolved_dir = None
        if category not in {"database", "messaging"}:
            resolved_dir = _resolve_dir_from_evidence(ev_ids, label)
            if resolved_dir:
                try:
                    validate_snapshot_paths([resolved_dir])
                except ValueError:
                    resolved_dir = None

        if resolved_dir and resolved_dir not in used_watch_paths:
            watch_path = resolved_dir
            path_kind = "directory"
        else:
            watch_path = _service_watch_token(label)
            if watch_path in used_watch_paths:
                watch_path = _service_watch_token(f"{label}-{cid[:6]}")
            path_kind = "service"

        used_watch_paths.add(watch_path)
        items.append(
            {
                "id": cid,
                "label": label[:160],
                "category": category[:40],
                "technology": technology[:120],
                "watch_path": watch_path[:240],
                "path_kind": path_kind,
            }
        )

    items.sort(
        key=lambda item: (
            _SERVICE_CATEGORY_ORDER.get(item["category"], 9),
            item["label"].casefold(),
        )
    )
    return items


def parse_github_profile_input(raw: str) -> str:
    """Normalize a GitHub profile URL, @handle or bare username into a strict GitHub login."""
    if not isinstance(raw, str):
        raise ValueError("invalid_github_username")
    text = raw.strip()
    if not text or len(text) > 200 or any(ord(c) < 32 or ord(c) == 127 for c in text):
        raise ValueError("invalid_github_username")
    lower = text.lower()
    if lower.startswith(("https://", "http://")):
        parsed = urlsplit(text)
        if (
            parsed.netloc.lower() not in {"github.com", "www.github.com"}
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("invalid_github_username")
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) != 1:
            raise ValueError("invalid_github_username")
        candidate = parts[0]
    elif lower.startswith(("github.com/", "www.github.com/")):
        parts = [p for p in text.split("/")[1:] if p]
        if len(parts) != 1:
            raise ValueError("invalid_github_username")
        candidate = parts[0]
    else:
        candidate = text.lstrip("@")
    if not _GITHUB_LOGIN_RE.fullmatch(candidate) or "--" in candidate:
        raise ValueError("invalid_github_username")
    return candidate


def safe_github_avatar_url(url: str | None) -> str | None:
    if not isinstance(url, str):
        return None
    cleaned = url.strip()
    if (
        not cleaned
        or len(cleaned) > 300
        or not cleaned.startswith(_AVATAR_PREFIX)
        or any(ord(c) < 32 or ord(c) == 127 for c in cleaned)
    ):
        return None
    return cleaned


def validate_watch_paths(paths: list[str]) -> list[str]:
    if len(paths) > 20:
        raise ValueError("too_many_watch_paths")
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in paths:
        if not isinstance(raw, str):
            raise ValueError("invalid_watch_path")
        item = raw.strip().replace("\\", "/")
        if item.startswith("/"):
            raise ValueError("invalid_watch_path")
        while item.startswith("./"):
            item = item[2:]
        item = item.rstrip("/")
        if not item:
            continue
        if len(item) > 240 or any(ord(c) < 32 or ord(c) == 127 for c in item):
            raise ValueError("invalid_watch_path")
        try:
            validate_snapshot_paths([item])
        except ValueError:
            raise ValueError("invalid_watch_path") from None
        if item not in seen:
            seen.add(item)
            cleaned.append(item)
    return cleaned


def attribute_commit(
    commit: dict,
    participants: list[dict],
) -> dict:
    """Resolve a GitHub commit's author to an active project participant when possible.

    Each participant dict carries:
    user_id, display_name, role, github_login, github_user_id,
    github_login_override, github_user_id_override, github_avatar_url.
    """
    author_gid = commit.get("author_github_id")
    author_login = (commit.get("author_login") or "").strip() or None
    author_name = (commit.get("author_name") or "").strip() or None
    avatar_url = safe_github_avatar_url(commit.get("author_avatar_url"))
    committer_login = (commit.get("committer_login") or "").strip() or None

    matched = None
    source_kind = "github_unlinked"

    if isinstance(author_gid, int) and author_gid > 0:
        for p in participants:
            if p.get("github_user_id_override") == author_gid:
                matched = p
                source_kind = "owner_mapped"
                break
        if matched is None:
            for p in participants:
                if p.get("github_user_id") == author_gid:
                    matched = p
                    source_kind = "profile_link"
                    break

    if matched is None and author_login:
        folded = author_login.lower()
        for p in participants:
            ov = (p.get("github_login_override") or "").lower()
            if ov and ov == folded:
                matched = p
                source_kind = "owner_mapped"
                break
        if matched is None:
            for p in participants:
                gl = (p.get("github_login") or "").lower()
                if gl and gl == folded:
                    matched = p
                    source_kind = "profile_link"
                    break

    if matched is not None:
        return {
            "display_name": matched["display_name"],
            "user_id": matched["user_id"],
            "role": matched["role"],
            "github_login": author_login
            or matched.get("github_login_override")
            or matched.get("github_login"),
            "avatar_url": avatar_url or safe_github_avatar_url(matched.get("github_avatar_url")),
            "attribution": source_kind,
            "committer_login": committer_login,
        }

    fallback_name = author_name or (f"@{author_login}" if author_login else "Tác giả GitHub")
    return {
        "display_name": fallback_name,
        "user_id": None,
        "role": None,
        "github_login": author_login,
        "avatar_url": avatar_url,
        "attribution": "github_unlinked",
        "committer_login": committer_login,
    }


def _area_key(path: str) -> str:
    parts = [p for p in path.split("/") if p]
    if len(parts) <= 1:
        return "Thư mục gốc"
    if len(parts) == 2:
        return parts[0]
    return f"{parts[0]}/{parts[1]}"


def _normalize_cross_service_scopes(scopes: list[dict] | None) -> list[dict]:
    normalized: list[dict] = []
    for raw in scopes or []:
        if not isinstance(raw, dict):
            continue
        label = str(raw.get("label") or "").strip()[:160]
        if not label:
            continue
        wp_raw = raw.get("watch_path")
        wp = str(wp_raw).strip().replace("\\", "/").strip("/")[:240] if wp_raw else None
        role = "dependency" if raw.get("role") == "dependency" else "caller"
        conf_raw = str(raw.get("confidence") or "high")
        conf = conf_raw if conf_raw in {"high", "medium", "low"} else "high"
        reasons = [
            str(r).strip()[:240] for r in (raw.get("reasons") or []) if str(r or "").strip()
        ][:6]
        ev_paths = [
            str(p).strip().replace("\\", "/").lstrip("/")[:300]
            for p in (raw.get("evidence_paths") or [])
            if str(p or "").strip()
        ][:8]
        normalized.append(
            {
                "label": label,
                "watch_path": wp or None,
                "category": str(raw.get("category") or "backend")[:40],
                "role": role,
                "confidence": conf,
                "reasons": reasons,
                "evidence_paths": ev_paths,
            }
        )
    return normalized[:40]


def summarize_commit_batch(
    *,
    changes: list[dict] | None = None,
    direct_paths: list[str] | None = None,
    indirect_paths: list[str] | None = None,
    impacted_files: list[dict] | None = None,
    cross_service_scopes: list[dict] | None = None,
    source_roots: list[str] | None = None,
    unresolved_clue_count: int = 0,
    coverage_status: str = "metadata_only",
    limitations: list[str] | None = None,
) -> tuple[dict, str]:
    """Build a bounded, human-friendly static summary payload and SHA-256 digest."""
    changes = changes or []
    direct = sorted(set(direct_paths or []))
    indirect = sorted(set(indirect_paths or []) - set(direct))
    impacted_files = impacted_files or []

    high_set: set[str] = set()
    medium_set: set[str] = set()
    strength_by_path: dict[str, int] = {}
    links: list[dict] = []
    seen_links: set[tuple[str, str]] = set()
    rank_map = {"high": 0, "medium": 1, "low": 2}
    for detail in impacted_files:
        path = detail.get("path")
        if not isinstance(path, str) or not path:
            continue
        strength = str(detail.get("impact_strength") or "medium")
        if strength == "high":
            high_set.add(path)
        elif strength == "medium":
            medium_set.add(path)
        strength_by_path[path] = min(strength_by_path.get(path, 2), rank_map.get(strength, 1))
        if strength in {"high", "medium"}:
            src = str(detail.get("source_path") or "")
            pair = (src, path)
            if src and pair not in seen_links:
                seen_links.add(pair)
                links.append(
                    {
                        "source_path": src,
                        "target_path": path,
                        "relation": "indirect"
                        if detail.get("relation") == "indirect"
                        else "direct",
                        "impact_strength": strength,
                        "is_test": bool(detail.get("is_test")),
                        "reason": str(detail.get("reason_text") or "")[:240],
                    }
                )

    links.sort(
        key=lambda item: (
            0 if item["impact_strength"] == "high" else 1,
            0 if item["relation"] == "direct" else 1,
            1 if item["is_test"] else 0,
            item["target_path"],
        )
    )
    direct.sort(key=lambda p: (strength_by_path.get(p, 1), p))
    indirect.sort(key=lambda p: (strength_by_path.get(p, 1), p))
    high_paths = sorted(high_set)[:120]
    medium_paths = sorted(medium_set - high_set)[:120]

    areas_map: dict[str, dict] = defaultdict(
        lambda: {"area": "", "file_count": 0, "added": 0, "modified": 0, "deleted": 0}
    )
    total_added = 0
    total_removed = 0
    top_symbols: list[dict] = []
    changed_paths: list[str] = []

    for item in changes:
        path = item["path"]
        kind = item.get("change", "modified")
        changed_paths.append(path)
        key = _area_key(path)
        bucket = areas_map[key]
        bucket["area"] = key
        bucket["file_count"] += 1
        if kind in {"added", "modified", "deleted"}:
            bucket[kind] += 1
        add_n = item.get("added_lines")
        rem_n = item.get("removed_lines")
        if isinstance(add_n, int):
            total_added += add_n
        if isinstance(rem_n, int):
            total_removed += rem_n
        for sym in item.get("changed_symbols") or []:
            if len(top_symbols) < 16:
                top_symbols.append(
                    {
                        "path": path,
                        "name": sym["name"],
                        "kind": sym["kind"],
                        "change": sym["change"],
                        "line_start": sym.get("line_start"),
                    }
                )

    cross_scopes = _normalize_cross_service_scopes(cross_service_scopes)
    areas = sorted(areas_map.values(), key=lambda x: (-x["file_count"], x["area"]))[:12]
    summary = {
        "coverage_status": coverage_status,
        "changed_file_count": len(changes),
        "total_added_lines": total_added if changes else None,
        "total_removed_lines": total_removed if changes else None,
        "areas": areas,
        "changed_paths": changed_paths[:60],
        "top_symbols": top_symbols,
        "direct_impact_paths": direct[:40],
        "indirect_impact_paths": indirect[:40],
        "high_impact_paths": high_paths,
        "medium_impact_paths": medium_paths,
        "impact_links": links[:60],
        "cross_service_scopes": cross_scopes,
        "direct_impact_count": len(direct),
        "indirect_impact_count": len(indirect),
        "unresolved_clue_count": max(0, int(unresolved_clue_count)),
        "source_roots": list(source_roots or [])[:16],
        "limitations": list(limitations or [])[:10],
    }
    encoded = json.dumps(summary, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    digest = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    return summary, digest


def _path_in_watch(path: str, watch_paths: list[str]) -> list[str]:
    hits: list[str] = []
    path_low = path.casefold()
    segments = [seg for seg in path_low.split("/") if seg]
    for wp in watch_paths:
        if wp.startswith("@service/"):
            slug = wp[len("@service/") :].strip().casefold()
            if slug and any(slug == seg or slug in seg for seg in segments):
                hits.append(wp)
        elif path == wp or path.startswith(wp + "/"):
            hits.append(wp)
    return hits


def match_cross_service_scopes(
    watch_paths: list[str],
    cross_service_scopes: list[dict] | None,
) -> tuple[list[str], list[str], list[str], str | None, int]:
    """Match a member's watch_paths against cross-service architecture impacts."""
    if not watch_paths or not cross_service_scopes:
        return [], [], [], None, 0

    matched_wps: list[str] = []
    evidence_files: list[str] = []
    reasons: list[str] = []
    matched_count = 0
    has_high = False
    has_medium = False

    for raw in cross_service_scopes:
        if not isinstance(raw, dict):
            continue
        label = str(raw.get("label") or "").strip()
        scope_wp = str(raw.get("watch_path") or "").strip().replace("\\", "/").strip("/")
        ev_paths = [
            str(p).strip().replace("\\", "/").lstrip("/")
            for p in (raw.get("evidence_paths") or [])
            if str(p or "").strip()
        ]
        slug_token = (
            f"@service/{re.sub(r'[^a-z0-9._-]+', '-', label.lower()).strip('-._')}" if label else ""
        )

        scope_hits: list[str] = []
        matched_subpaths: list[str] = []
        for wp in watch_paths:
            wp_clean = str(wp).strip().replace("\\", "/").strip("/")
            if not wp_clean:
                continue
            hit = False
            if slug_token and wp_clean.lower() == slug_token:
                hit = True
            elif scope_wp and (
                wp_clean == scope_wp
                or scope_wp.startswith(wp_clean + "/")
                or wp_clean.startswith(scope_wp + "/")
            ):
                hit = True
            else:
                for fp in ev_paths:
                    if fp == wp_clean or fp.startswith(wp_clean + "/"):
                        hit = True
                        if fp not in matched_subpaths:
                            matched_subpaths.append(fp)
            if hit:
                if wp not in scope_hits:
                    scope_hits.append(wp)
                if scope_wp and (wp_clean == scope_wp or scope_wp.startswith(wp_clean + "/")):
                    for fp in ev_paths:
                        if fp not in matched_subpaths:
                            matched_subpaths.append(fp)
                elif slug_token and wp_clean.lower() == slug_token:
                    for fp in ev_paths:
                        if fp not in matched_subpaths:
                            matched_subpaths.append(fp)
                else:
                    for fp in ev_paths:
                        if (
                            fp == wp_clean or fp.startswith(wp_clean + "/")
                        ) and fp not in matched_subpaths:
                            matched_subpaths.append(fp)

        if not scope_hits:
            continue
        matched_count += 1
        conf = str(raw.get("confidence") or "medium")
        if conf == "high":
            has_high = True
        else:
            has_medium = True
        for wp in scope_hits:
            if wp not in matched_wps:
                matched_wps.append(wp)
        for fp in matched_subpaths or ev_paths:
            if fp not in evidence_files:
                evidence_files.append(fp)
        scope_reasons = [str(r).strip() for r in (raw.get("reasons") or []) if str(r or "").strip()]
        if not scope_reasons and label:
            scope_reasons = [f"Ảnh hưởng chéo qua {label}"]
        for r in scope_reasons:
            if r not in reasons:
                reasons.append(r)

    if matched_count == 0:
        return [], [], [], None, 0
    strength = "high" if has_high else ("medium" if has_medium else "low")
    return matched_wps, evidence_files[:12], reasons[:8], strength, matched_count


def match_watch_paths_detailed(
    changed_paths: list[str],
    direct_paths: list[str],
    indirect_paths: list[str],
    watch_paths: list[str],
    *,
    high_impact_paths: list[str] | None = None,
    medium_impact_paths: list[str] | None = None,
    cross_service_scopes: list[dict] | None = None,
) -> tuple[bool, list[str], list[str], str | None, str | None]:
    """Match watched paths against changed files, file impacts, and cross-service callers."""
    if not watch_paths:
        return False, [], [], None, None

    direct_watch_hits: list[str] = []
    direct_files: list[str] = []
    for p in changed_paths:
        matched_wps = _path_in_watch(p, watch_paths)
        if matched_wps:
            direct_files.append(p)
            for wp in matched_wps:
                if wp not in direct_watch_hits:
                    direct_watch_hits.append(wp)

    has_strength_split = bool(high_impact_paths or medium_impact_paths)
    high_set = set(high_impact_paths or [])
    medium_set = set(medium_impact_paths or [])
    impact_candidates = (
        [*list(high_impact_paths or []), *list(medium_impact_paths or [])]
        if has_strength_split
        else [*direct_paths, *indirect_paths]
    )

    impact_watch_hits: list[str] = []
    impact_files: list[str] = []
    matched_high = False
    matched_medium = False
    for p in impact_candidates:
        matched_wps = _path_in_watch(p, watch_paths)
        if matched_wps:
            if p not in impact_files:
                impact_files.append(p)
            if p in high_set:
                matched_high = True
            elif p in medium_set or not has_strength_split:
                matched_medium = True
            for wp in matched_wps:
                if wp not in impact_watch_hits:
                    impact_watch_hits.append(wp)

    cross_wps, cross_files, _cross_reasons, cross_strength, _cross_n = match_cross_service_scopes(
        watch_paths, cross_service_scopes
    )

    combined_watches = list(dict.fromkeys([*direct_watch_hits, *impact_watch_hits, *cross_wps]))
    combined_files = list(dict.fromkeys([*direct_files, *impact_files, *cross_files]))[:20]
    if not combined_watches:
        return False, [], [], None, None
    reason = "direct_change" if direct_watch_hits else "impact_propagation"
    strength: str | None = (
        "high"
        if (direct_watch_hits or matched_high or cross_strength == "high")
        else ("medium" if (matched_medium or cross_strength == "medium") else "low")
    )
    return True, combined_watches, combined_files, reason, strength


def match_watch_paths(
    changed_paths: list[str],
    direct_paths: list[str],
    indirect_paths: list[str],
    watch_paths: list[str],
    *,
    high_impact_paths: list[str] | None = None,
    medium_impact_paths: list[str] | None = None,
    cross_service_scopes: list[dict] | None = None,
) -> tuple[bool, list[str], str | None]:
    """Check whether any watched folder/file is directly changed or impacted."""
    touches, matched, _files, reason, _strength = match_watch_paths_detailed(
        changed_paths,
        direct_paths,
        indirect_paths,
        watch_paths,
        high_impact_paths=high_impact_paths,
        medium_impact_paths=medium_impact_paths,
        cross_service_scopes=cross_service_scopes,
    )
    return touches, matched, reason


def validate_impact_ack_note(note: str | None) -> str:
    """Validate optional 2-way acknowledgement note (bounded, safe text)."""
    if note is None:
        return ""
    if not isinstance(note, str):
        raise ValueError("invalid_ack_note")
    cleaned = note.strip()
    if len(cleaned) > 500 or any(ord(c) < 32 and c not in "\n\t" or ord(c) == 127 for c in cleaned):
        raise ValueError("invalid_ack_note")
    if cleaned and not safe_output(cleaned):
        raise ValueError("invalid_ack_note")
    return cleaned


_TEST_PATH_RE = re.compile(
    r"(?:^|/)(?:tests?|__tests__)/|(?:^|/)test_[^/]+|\.(?:spec|test)\.[^/]+$", re.IGNORECASE
)


def compute_affected_members(
    participants: list[dict],
    *,
    changed_paths: list[str],
    direct_paths: list[str],
    indirect_paths: list[str],
    high_impact_paths: list[str] | None = None,
    medium_impact_paths: list[str] | None = None,
    cross_service_scopes: list[dict] | None = None,
    author_user_ids: set[str] | None = None,
    acks_by_user: dict[str, dict] | None = None,
) -> tuple[list[dict], int]:
    """Compute affected team members (with watch_paths + 2-way ack state) & unaffected count."""
    authors = author_user_ids or set()
    acks = acks_by_user or {}
    high_set = set(high_impact_paths or [])
    medium_set = set(medium_impact_paths or [])
    has_split = bool(high_set or medium_set)

    affected: list[dict] = []
    unaffected = 0
    for member in participants:
        uid = str(member["user_id"])
        wps = list(member.get("watch_paths") or [])
        ack = acks.get(uid)
        _, _, file_level_files, _, _ = match_watch_paths_detailed(
            changed_paths,
            direct_paths,
            indirect_paths,
            wps,
            high_impact_paths=high_impact_paths,
            medium_impact_paths=medium_impact_paths,
        )
        touches, matched_wps, matched_files, reason, _strength = match_watch_paths_detailed(
            changed_paths,
            direct_paths,
            indirect_paths,
            wps,
            high_impact_paths=high_impact_paths,
            medium_impact_paths=medium_impact_paths,
            cross_service_scopes=cross_service_scopes,
        )
        _cs_wps, _cs_files, cross_reasons, _cs_strength, cross_n = match_cross_service_scopes(
            wps, cross_service_scopes
        )
        if not touches and ack is None:
            unaffected += 1
            continue
        high_n = sum(1 for f in file_level_files if f in high_set or f in changed_paths)
        medium_n = sum(
            1
            for f in file_level_files
            if f not in high_set and f not in changed_paths and (f in medium_set or not has_split)
        )
        test_n = sum(1 for f in matched_files if _TEST_PATH_RE.search(f))
        affected.append(
            {
                "user_id": uid,
                "display_name": member["display_name"],
                "github_login": member.get("effective_github_login"),
                "avatar_url": member.get("github_avatar_url"),
                "role": member["role"],
                "is_author": uid in authors,
                "matched_watch_paths": matched_wps
                or list((ack or {}).get("matched_watch_paths") or []),
                "impacted_files": matched_files[:12],
                "high_count": high_n,
                "medium_count": medium_n,
                "test_count": test_n,
                "cross_service_count": cross_n,
                "cross_service_reasons": cross_reasons[:4],
                "reason": reason,
                "ack_status": ack["status"] if ack else None,
                "ack_note": ack["note"] if ack else "",
                "ack_updated_at": ack["updated_at"] if ack else None,
            }
        )

    affected.sort(
        key=lambda item: (
            1 if item["is_author"] else 0,
            -item["high_count"],
            -item["cross_service_count"],
            -item["medium_count"],
            item["display_name"].casefold(),
        )
    )
    return affected, unaffected


def validate_commit_ai_summary(raw: dict, allowed_paths: set[str]) -> dict:
    """Validate structured AI commit summary output; never trust unverified paths or unsafe text."""
    if not isinstance(raw, dict):
        raise ValueError("provider_invalid_output")
    headline = raw.get("headline")
    if not isinstance(headline, str) or not 4 <= len(headline.strip()) <= 240:
        raise ValueError("provider_invalid_output")
    headline = headline.strip()
    if not safe_output(headline):
        raise ValueError("provider_invalid_output")

    def clean_list(field: str, *, min_len: int = 0, max_len: int = 8) -> list[str]:
        value = raw.get(field)
        if not isinstance(value, list):
            raise ValueError("provider_invalid_output")
        items: list[str] = []
        for entry in value[:max_len]:
            if not isinstance(entry, str):
                raise ValueError("provider_invalid_output")
            cleaned = entry.strip()
            if not cleaned or len(cleaned) > 360 or not safe_output(cleaned):
                raise ValueError("provider_invalid_output")
            items.append(cleaned)
        if len(items) < min_len:
            raise ValueError("provider_invalid_output")
        return items

    what_changed = clean_list("what_changed", min_len=1, max_len=6)
    attention_areas = clean_list("attention_areas", min_len=0, max_len=6)
    suggested_checks = clean_list("suggested_checks", min_len=0, max_len=6)
    limitations = clean_list("limitations", min_len=0, max_len=6)

    raw_paths = raw.get("evidence_paths", [])
    if not isinstance(raw_paths, list):
        raise ValueError("provider_invalid_output")
    evidence_paths = [
        p.strip() for p in raw_paths if isinstance(p, str) and p.strip() in allowed_paths
    ][:12]

    return {
        "headline": headline,
        "what_changed": what_changed,
        "attention_areas": attention_areas,
        "suggested_checks": suggested_checks,
        "limitations": limitations,
        "evidence_paths": evidence_paths,
    }
