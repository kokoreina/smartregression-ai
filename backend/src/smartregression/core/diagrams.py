"""Pure projections over Git metadata and canonical graphs; never infer runtime execution."""

import hashlib
from collections import defaultdict, deque

from smartregression.contracts.diagrams import (
    DiagramDocument,
    DiagramEdge,
    DiagramNode,
    DiagramQuery,
    DiagramStep,
)
from smartregression.contracts.explorer import ExplorerGraph, GraphEvidence
from smartregression.contracts.repository import RepositoryTree

VERSION = "diagram-projection/3"


def identity(*values: str) -> str:
    return "d" + hashlib.sha256("\0".join(values).encode()).hexdigest()[:24]


def under(path: str, scope: str) -> bool:
    return not scope or path == scope or path.startswith(scope + "/")


def structure_document(tree: RepositoryTree, query: DiagramQuery) -> DiagramDocument:
    entries = {entry.path: entry for entry in tree.entries}
    if query.scope and query.scope not in entries:
        raise ValueError("unknown_focus_path")
    visible = []
    search = query.search.strip().casefold()
    matches = (
        {p for p in entries if under(p, query.scope) and search in p.casefold()}
        if search
        else set()
    )
    root = query.scope
    nodes = [
        DiagramNode(
            id=identity(tree.repository_url, tree.commit, root),
            path=root,
            label=root.rsplit("/", 1)[-1] if root else tree.repository_url.rsplit("/", 1)[-1],
            kind="directory" if root else "repository",
            member_count=sum(under(p, root) for p in entries if entries[p].kind == "file"),
        )
    ]
    for path, entry in sorted(entries.items()):
        if path == root or not under(path, root):
            continue
        parent = path.rsplit("/", 1)[0] if "/" in path else ""
        if search:
            shown = path in matches or any(p.startswith(path + "/") for p in matches)
        else:
            ancestors = parent[len(root) :].strip("/").split("/") if parent != root else []
            parts = root.split("/") if root else []
            shown = True
            for part in ancestors:
                if not part:
                    continue
                parts.append(part)
                if "/".join(parts) not in query.expanded:
                    shown = False
                    break
        if shown:
            visible.append((path, parent, entry))
    if len(visible) + 1 > 150:
        raise ValueError("diagram_scope_limit")
    for path, parent, entry in visible:
        proof = GraphEvidence(
            id=identity(tree.repository_url, tree.commit, path, "metadata"),
            commit=tree.commit,
            path=path,
            kind="metadata",
        )
        nodes.append(
            DiagramNode(
                id=identity(tree.repository_url, tree.commit, path),
                path=path,
                label=path.rsplit("/", 1)[-1],
                kind=entry.kind,
                parent=identity(tree.repository_url, tree.commit, parent),
                member_count=sum(
                    p.startswith(path + "/") and entries[p].kind == "file" for p in entries
                ),
                evidence=[proof],
            )
        )
    edges = [
        DiagramEdge(id=identity(n.parent, n.id), source=n.parent, target=n.id, kind="contains")
        for n in nodes[1:]
    ]
    return DiagramDocument(
        repository_url=tree.repository_url,
        commit=tree.commit,
        config_digest=identity(VERSION, tree.tree_sha),
        mode="structure",
        scope=root,
        title="Cấu trúc repository",
        view_query=query,
        nodes=nodes,
        edges=edges,
        total_nodes=len(entries) + 1,
        total_edges=len(entries),
        flow_kind="containment",
        limitations=["Quan hệ chứa từ cây Git; không phải dependency hoặc luồng thực thi."],
    )


def dependency_document(graph: ExplorerGraph, url: str, query: DiagramQuery) -> DiagramDocument:
    files = {n.path for n in graph.nodes if n.kind == "file"}
    if query.scope and not any(under(p, query.scope) for p in files):
        raise ValueError("unknown_focus_path")
    if query.focus and query.focus not in files:
        raise ValueError("unknown_focus_path")
    candidates = [e for e in graph.edges if e.kind == query.relation]
    chosen = {p for p in files if under(p, query.scope)}
    if query.focus:
        adjacent = defaultdict(set)
        for edge in candidates:
            if query.direction in {"both", "dependencies"}:
                adjacent[edge.source_path].add(edge.target_path)
            if query.direction in {"both", "dependents"}:
                adjacent[edge.target_path].add(edge.source_path)
        selected, queue = set(), deque([(query.focus, 0)])
        while queue:
            path, depth = queue.popleft()
            if path in selected:
                continue
            selected.add(path)
            if depth < query.depth:
                queue.extend((p, depth + 1) for p in sorted(adjacent[path]))
        chosen &= selected
    grouped = query.mode == "architecture"
    if not grouped and query.relation == "calls":
        return symbol_document(graph, url, query, chosen)

    def group(path):
        if not grouped:
            return path
        relative = path[len(query.scope) :].lstrip("/") if query.scope else path
        first = relative.split("/")[0]
        return (query.scope + "/" if query.scope else "") + first

    groups = defaultdict(list)
    for path in sorted(chosen):
        groups[group(path)].append(path)
    search = query.search.strip().casefold()
    if search:
        groups = {
            key: values
            for key, values in groups.items()
            if any(search in p.casefold() for p in values)
        }
    aggregate = {}
    for edge in candidates:
        if edge.source_path not in chosen or edge.target_path not in chosen:
            continue
        source, target = group(edge.source_path), group(edge.target_path)
        if source not in groups or target not in groups or grouped and source == target:
            continue
        key = source, target
        aggregate.setdefault(key, []).append(edge)
    rank = defaultdict(int)
    for source, target in aggregate:
        rank[source] += 1
        rank[target] += 1
    ordered = sorted(
        groups, key=lambda p: (p != group(query.focus) if query.focus else False, -rank[p], p)
    )
    total_nodes, total_edges = len(ordered), len(aggregate)
    shown = set(ordered[:150])
    nodes = [
        DiagramNode(
            id=identity(graph.repository_id, graph.commit, graph.config_digest, key),
            path=key,
            label=key.rsplit("/", 1)[-1],
            kind="module" if grouped and key not in files else "file",
            member_count=len(groups[key]),
            members=groups[key],
            evidence=[
                GraphEvidence(
                    id=identity(graph.repository_id, graph.commit, key, "metadata"),
                    commit=graph.commit,
                    path=key,
                    kind="metadata",
                )
            ],
        )
        for key in ordered[:150]
    ]
    by_path = {n.path: n.id for n in nodes}
    edges = [
        DiagramEdge(
            id=identity(by_path[s], by_path[t], query.relation),
            source=by_path[s],
            target=by_path[t],
            kind=query.relation,
            weight=len(values),
            evidence=list({e.evidence.id: e.evidence for e in values}.values())[:5],
        )
        for (s, t), values in sorted(aggregate.items())
        if s in shown and t in shown
    ][:1000]
    by_id = {n.id: n for n in nodes}
    steps = [
        DiagramStep(
            title=f"{by_id[e.source].label} → {by_id[e.target].label}",
            description=(
                f"{'Lời gọi tĩnh' if query.relation == 'calls' else 'Dependency import'}: "
                f"{e.weight} quan hệ quan sát được. Mở bằng chứng để đối chiếu."
            ),
            node_ids=[e.source, e.target],
            edge_ids=[e.id],
        )
        for e in edges[:20]
    ]
    return DiagramDocument(
        repository_url=url,
        commit=graph.commit,
        config_digest=graph.config_digest,
        mode=query.mode,
        scope=query.scope,
        title="Kiến trúc module" if grouped else "Quan hệ phụ thuộc",
        view_query=query,
        nodes=nodes,
        edges=edges,
        steps=steps,
        coverage=graph.coverage,
        flow_kind="static_calls" if query.relation == "calls" else "module_dependencies",
        total_nodes=total_nodes,
        total_edges=total_edges,
        truncated=total_nodes > 150 or total_edges > len(edges),
        limitations=[
            "Sơ đồ cấu trúc tĩnh, chưa phải runtime trace hoặc thứ tự xử lý request.",
            "Vai trò dịch vụ và luồng runtime chưa được xác lập chỉ từ import/call.",
            "Kiến trúc gom theo nhánh trong scope; mở nhóm để xem sâu hơn.",
            "Mỗi cạnh tổng hợp hiển thị tối đa 5 bằng chứng mẫu; trọng số giữ tổng quan hệ.",
        ],
    )


def symbol_document(
    graph: ExplorerGraph, url: str, query: DiagramQuery, files: set[str]
) -> DiagramDocument:
    """Keep symbol identities; two functions in one file must not collapse into one caller."""
    facts = {node.id: node for node in graph.nodes}
    relations = [
        edge
        for edge in graph.edges
        if edge.kind == "calls" and edge.source_path in files and edge.target_path in files
    ]
    identities = {value for edge in relations for value in (edge.source, edge.target)}
    search = query.search.strip().casefold()
    ordered = sorted(
        (
            facts[key]
            for key in identities
            if not search
            or search in (facts[key].path + " " + (facts[key].symbol or "")).casefold()
        ),
        key=lambda node: (node.path, node.symbol or "", node.id),
    )
    shown = {node.id for node in ordered[:150]}
    mapped = {
        key: identity(graph.repository_id, graph.commit, graph.config_digest, "symbol", key)
        for key in shown
    }
    nodes = [
        DiagramNode(
            id=mapped[node.id],
            path=node.path,
            label=node.symbol or node.label,
            kind=node.kind,
            evidence=[node.evidence] if node.evidence else [],
            members=[node.path],
        )
        for node in ordered[:150]
    ]
    edges = [
        DiagramEdge(
            id=identity(edge.id, "symbol"),
            source=mapped[edge.source],
            target=mapped[edge.target],
            kind="calls",
            evidence=[edge.evidence],
        )
        for edge in relations
        if edge.source in shown and edge.target in shown
    ][:1000]
    by_id = {node.id: node for node in nodes}
    return DiagramDocument(
        repository_url=url,
        commit=graph.commit,
        config_digest=graph.config_digest,
        mode="dependencies",
        scope=query.scope,
        title="Lời gọi tĩnh giữa các symbol",
        view_query=query,
        nodes=nodes,
        edges=edges,
        coverage=graph.coverage,
        flow_kind="static_calls",
        total_nodes=len(ordered),
        total_edges=len(relations),
        truncated=len(ordered) > 150 or len(relations) > len(edges),
        steps=[
            DiagramStep(
                title=f"{by_id[e.source].label} → {by_id[e.target].label}",
                description="Lời gọi phân giải được trong source; chưa chứng minh thứ tự thực thi.",
                node_ids=[e.source, e.target],
                edge_ids=[e.id],
            )
            for e in edges[:20]
        ],
        limitations=[
            "Static calls, không phải runtime trace; dynamic dispatch chưa được suy đoán.",
            f"{len(graph.unresolved)} điểm chưa phân giải trong toàn snapshot.",
        ],
    )
