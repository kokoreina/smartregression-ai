"""Generic per-file diff, AST changed symbols, per-file dependents, and unresolved clues."""

import difflib
import re
from collections import defaultdict, deque
from collections.abc import Callable, Iterable, Mapping

from smartregression.contracts.explorer import ExplorerGraph, UnresolvedRelation
from smartregression.contracts.repository_jobs import ChangedSymbol, UnresolvedClue
from smartregression.core.explorer.parsing import (
    ParsedFile,
    call_js_parser,
    is_js_ts_path,
)
from smartregression.core.explorer.python import parse_python
from smartregression.core.explorer.semantic_change import classify_semantic_change
from smartregression.core.retrieval.exclusions import contains_recognized_secret

MAX_DIFF_LINES = 36
MAX_LINE_CHARS = 180
MAX_SYMBOLS = 24
MAX_DEPENDENTS_PER_FILE = 30
MAX_CLUES_TOTAL = 60
MAX_CLUES_PER_FILE = 5


def _parse_for_symbols(
    path: str,
    source: str | None,
    parse_javascript: Callable[[str], ParsedFile] | None,
) -> ParsedFile | None:
    if not source:
        return None
    try:
        if path.endswith(".py"):
            return parse_python(source)
        if is_js_ts_path(path) and parse_javascript is not None:
            return call_js_parser(parse_javascript, source, path)
    except ValueError, RecursionError, UnicodeError:
        return None
    return None


def _changed_line_sets(old_lines: list[str], new_lines: list[str]) -> tuple[set[int], set[int]]:
    matcher = difflib.SequenceMatcher(None, old_lines, new_lines, autojunk=False)
    old_changed: set[int] = set()
    new_changed: set[int] = set()
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        if i2 > i1:
            old_changed.update(range(i1 + 1, i2 + 1))
        if j2 > j1:
            new_changed.update(range(j1 + 1, j2 + 1))
    return old_changed, new_changed


def _overlaps(start: int, end: int, lines: set[int]) -> bool:
    return any(line in lines for line in range(start, end + 1))


def summarize_file_change(
    path: str,
    change: str,
    old_source: str | None,
    new_source: str | None,
    parse_javascript: Callable[[str], ParsedFile] | None = None,
    *,
    include_diff: bool = True,
    same_blob_sha: bool = False,
) -> dict:
    """Compute bounded diff, semantic tier, line delta and AST changed symbols without exec."""
    semantic_impact, semantic_reason = classify_semantic_change(
        path,
        change,
        old_source,
        new_source,
        same_blob_sha=same_blob_sha,
    )
    if old_source is None and new_source is None:
        return {
            "added_lines": None,
            "removed_lines": None,
            "changed_symbols": [],
            "diff_excerpt": [],
            "diff_truncated": False,
            "semantic_impact": semantic_impact,
            "semantic_reason": semantic_reason,
        }
    old_lines = (old_source or "").splitlines()
    new_lines = (new_source or "").splitlines()
    old_changed, new_changed = _changed_line_sets(old_lines, new_lines)
    added_lines = len(new_changed)
    removed_lines = len(old_changed)

    secret_found = bool(
        (old_source and contains_recognized_secret(old_source))
        or (new_source and contains_recognized_secret(new_source))
    )
    diff_excerpt: list[str] = []
    diff_truncated = secret_found
    if include_diff and not secret_found:
        raw_diff = list(
            difflib.unified_diff(
                old_lines,
                new_lines,
                fromfile=f"a/{path}",
                tofile=f"b/{path}",
                n=2,
                lineterm="",
            )
        )
        # Skip the --- / +++ header lines (redundant with selected path) and keep @@ + hunks.
        body = [line for line in raw_diff if not line.startswith(("--- ", "+++ "))]
        if len(body) > MAX_DIFF_LINES:
            diff_truncated = True
            body = body[:MAX_DIFF_LINES]
        diff_excerpt = [
            line[:MAX_LINE_CHARS] + ("…" if len(line) > MAX_LINE_CHARS else "") for line in body
        ]

    changed_symbols: list[ChangedSymbol] = []
    if semantic_impact != "cosmetic":
        old_parsed = _parse_for_symbols(path, old_source, parse_javascript)
        new_parsed = _parse_for_symbols(path, new_source, parse_javascript)
        if old_parsed or new_parsed:
            old_map = (
                {s.name: s for s in old_parsed.symbols}
                if old_parsed and not old_parsed.syntax_error
                else {}
            )
            new_map = (
                {s.name: s for s in new_parsed.symbols}
                if new_parsed and not new_parsed.syntax_error
                else {}
            )
            for name in sorted(new_map.keys() | old_map.keys()):
                old_sym = old_map.get(name)
                new_sym = new_map.get(name)
                if new_sym and not old_sym:
                    changed_symbols.append(
                        ChangedSymbol(
                            name=name,
                            kind=new_sym.kind,
                            change="added",
                            line_start=new_sym.start,
                            line_end=new_sym.end,
                        )
                    )
                elif old_sym and not new_sym:
                    changed_symbols.append(
                        ChangedSymbol(
                            name=name,
                            kind=old_sym.kind,
                            change="deleted",
                            line_start=old_sym.start,
                            line_end=old_sym.end,
                        )
                    )
                elif old_sym and new_sym:
                    if _overlaps(old_sym.start, old_sym.end, old_changed) or _overlaps(
                        new_sym.start, new_sym.end, new_changed
                    ):
                        changed_symbols.append(
                            ChangedSymbol(
                                name=name,
                                kind=new_sym.kind,
                                change="modified",
                                line_start=new_sym.start,
                                line_end=new_sym.end,
                            )
                        )
    changed_symbols.sort(key=lambda s: (s.line_start or 0, s.name))
    return {
        "added_lines": added_lines,
        "removed_lines": removed_lines,
        "changed_symbols": changed_symbols[:MAX_SYMBOLS],
        "diff_excerpt": diff_excerpt,
        "diff_truncated": diff_truncated,
        "semantic_impact": semantic_impact,
        "semantic_reason": semantic_reason,
    }


def reverse_import_map(graph: ExplorerGraph | None) -> dict[str, list[str]]:
    if graph is None:
        return {}
    reverse: dict[str, set[str]] = defaultdict(set)
    for edge in graph.edges:
        if edge.kind == "imports" and edge.source_path != edge.target_path:
            reverse[edge.target_path].add(edge.source_path)
    return {k: sorted(v) for k, v in reverse.items()}


def dependents_for_file(
    reverse: Mapping[str, list[str]],
    path: str,
    *,
    limit: int = MAX_DEPENDENTS_PER_FILE,
) -> tuple[list[str], list[str], int, int]:
    """Return (direct[:limit], indirect[:limit], total_direct, total_indirect) for one file."""
    direct_items, indirect_items, direct_cnt, indirect_cnt, _ = dependents_with_chains(
        reverse, path, direct_limit=limit, indirect_limit=limit
    )
    return (direct_items, indirect_items, direct_cnt, indirect_cnt)


def dependents_with_chains(
    reverse: Mapping[str, list[str]],
    path: str,
    *,
    direct_limit: int = 80,
    indirect_limit: int = 60,
) -> tuple[list[str], list[str], int, int, dict[str, list[str]]]:
    """Return per-file direct/indirect dependents plus exact shortest BFS chains for indirects."""
    direct_set = set(reverse.get(path, ()))
    visited = {path} | direct_set
    predecessor: dict[str, str] = {dep: path for dep in direct_set}
    queue = deque(sorted(direct_set))
    indirect_ordered: list[str] = []
    while queue:
        current = queue.popleft()
        for consumer in reverse.get(current, ()):
            if consumer not in visited:
                visited.add(consumer)
                predecessor[consumer] = current
                indirect_ordered.append(consumer)
                queue.append(consumer)
    direct_sorted = sorted(direct_set)
    # Keep BFS-closest indirect dependents first so shallow 2-hop items are never dropped
    selected_indirect = indirect_ordered[:indirect_limit]
    indirect_chains: dict[str, list[str]] = {}
    for dep in selected_indirect:
        seq = [dep]
        while seq[-1] in predecessor and len(seq) < 16:
            seq.append(predecessor[seq[-1]])
        if len(seq) >= 3:
            indirect_chains[dep] = list(reversed(seq))
    return (
        direct_sorted[:direct_limit],
        selected_indirect,
        len(direct_sorted),
        len(indirect_ordered),
        indirect_chains,
    )


def collect_unresolved_clues(
    changed_paths: Iterable[str],
    unresolved: Iterable[UnresolvedRelation],
) -> list[UnresolvedClue]:
    """Match unresolved import/call references mentioning a changed file's module stem."""
    stems: dict[str, str] = {}
    for path in sorted(set(changed_paths)):
        filename = path.rsplit("/", 1)[-1]
        stem = filename.rsplit(".", 1)[0] if "." in filename else filename
        if stem == "__init__" and "/" in path:
            stem = path.rsplit("/", 2)[-2]
        if len(stem) >= 4 and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", stem):
            stems.setdefault(stem.lower(), path)
    if not stems:
        return []
    clues: list[UnresolvedClue] = []
    per_file: dict[str, int] = defaultdict(int)
    seen: set[tuple[str, str, str, int | None]] = set()
    for rel in unresolved:
        if not rel.reference or not rel.path:
            continue
        tokens = [tok.lower() for tok in re.split(r"[^A-Za-z0-9_-]+", rel.reference) if tok]
        for token in tokens:
            changed_path = stems.get(token)
            if not changed_path or changed_path == rel.path:
                continue
            key = (changed_path, rel.path, rel.reference, rel.line)
            if key in seen or per_file[changed_path] >= MAX_CLUES_PER_FILE:
                continue
            seen.add(key)
            per_file[changed_path] += 1
            clues.append(
                UnresolvedClue(
                    changed_path=changed_path,
                    referencing_path=rel.path,
                    reference=rel.reference[:160],
                    reason=rel.reason,
                    line=rel.line,
                )
            )
            if len(clues) >= MAX_CLUES_TOTAL:
                return clues
    return clues
