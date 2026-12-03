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


def summarize_commit_batch(
    *,
    changes: list[dict] | None = None,
    direct_paths: list[str] | None = None,
    indirect_paths: list[str] | None = None,
    source_roots: list[str] | None = None,
    unresolved_clue_count: int = 0,
    coverage_status: str = "metadata_only",
    limitations: list[str] | None = None,
) -> tuple[dict, str]:
    """Build a bounded, human-friendly static summary payload and SHA-256 digest."""
    changes = changes or []
    direct = sorted(set(direct_paths or []))
    indirect = sorted(set(indirect_paths or []) - set(direct))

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
        "direct_impact_count": len(direct),
        "indirect_impact_count": len(indirect),
        "unresolved_clue_count": max(0, int(unresolved_clue_count)),
        "source_roots": list(source_roots or [])[:16],
        "limitations": list(limitations or [])[:10],
    }
    encoded = json.dumps(summary, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    digest = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    return summary, digest


def match_watch_paths(
    changed_paths: list[str],
    direct_paths: list[str],
    indirect_paths: list[str],
    watch_paths: list[str],
) -> tuple[bool, list[str], str | None]:
    """Check whether any watched folder/file is directly changed or impacted."""
    if not watch_paths:
        return False, [], None

    def matches_any(paths: list[str]) -> list[str]:
        hits: list[str] = []
        for wp in watch_paths:
            prefix = wp + "/"
            if any(p == wp or p.startswith(prefix) for p in paths):
                hits.append(wp)
        return hits

    direct_hits = matches_any(changed_paths)
    impact_hits = matches_any([*direct_paths, *indirect_paths])
    combined = list(dict.fromkeys([*direct_hits, *impact_hits]))
    if not combined:
        return False, [], None
    reason = "direct_change" if direct_hits else "impact_propagation"
    return True, combined, reason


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
