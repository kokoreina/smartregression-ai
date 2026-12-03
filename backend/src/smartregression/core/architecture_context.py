"""Deterministic bounded consent packets and source-bound proposal validation."""

import hashlib
import json
import re
from pathlib import PurePosixPath

from smartregression.contracts.architecture_system import (
    SystemContext,
    SystemExcerpt,
    SystemProposal,
)
from smartregression.contracts.explorer import GraphEvidence
from smartregression.core.architecture_discovery import (
    package_roots,
    source_priority,
    supporting_source,
)
from smartregression.core.architecture_system import CATEGORIES, identity
from smartregression.core.explorer.assistant_policy import safe_repository_text


def offered_files(files, paths, ordinal):
    """Keep current file IDs available for deeper reads, plus bounded discovery."""
    current = [f for f in files if f["path"] in paths]
    offered = {f["id"]: f for f in [*current, *files[ordinal * 20 : (ordinal + 1) * 20]]}
    return [
        {"id": f["id"], "path": f["path"][-200:], "lines": f["lines"]}
        for f in list(offered.values())[:20]
    ]


def architecture_context(document, sources):
    # Balance the bounded AI context across observed roles and environments. A
    # backend with hundreds of routes must not crowd cloud/frontend evidence out.
    proofs = {p.id: p for p in document.evidence}
    buckets = {}
    for component in document.components:
        bucket = buckets.setdefault((component.environment, component.category), [])
        bucket.extend(component.evidence_ids[:1])
    identities = []
    for index in range(max((len(b) for b in buckets.values()), default=0)):
        identities.extend(b[index] for b in buckets.values() if index < len(b))
    references = [(p, 1) for p in sorted(sources) if p.lower() == "readme.md"]
    references += [(proofs[i].path, max(1, (proofs[i].line_start or 1) - 10)) for i in identities]
    references += [(p.path, max(1, (p.line_start or 1) - 10)) for p in document.evidence]
    roots = package_roots(sources)
    buckets = {}
    for path in sorted(sources, key=lambda p: source_priority(p, roots)):
        root = max((r for r in roots if not r or path.startswith(r + "/")), key=len, default="")
        buckets.setdefault(root, []).append(path)
    references += [
        (paths[i], 1)
        for i in range(max(map(len, buckets.values()), default=0))
        for paths in buckets.values()
        if i < len(paths)
    ]
    seen, packets, current, size = set(), [], [], 0
    for path, start in references:
        if (path, start // 30) in seen or path not in sources:
            continue
        seen.add((path, start // 30))
        lines = sources[path].splitlines()
        chosen = []
        for line in lines[start - 1 : start + 69]:
            if len("\n".join([*chosen, line]).encode()) > 4500:
                break
            chosen.append(line)
        text = "\n".join(chosen)
        if not text.strip():
            continue
        count = len(text.encode())
        if current and (
            size + count > 9000 or len({e.evidence.path for e in current} | {path}) > 5
        ):
            packets.append(current)
            current, size = [], 0
            if len(packets) == 8:
                break
        proof = GraphEvidence(
            id=identity(document.commit, path, str(start), str(start + len(chosen) - 1)),
            commit=document.commit,
            path=path,
            line_start=start,
            line_end=start + len(chosen) - 1,
        )
        current.append(SystemExcerpt(evidence=proof, content=text))
        size += count
    if current and len(packets) < 8:
        packets.append(current)
    serialized = [[e.model_dump(mode="json") for e in packet] for packet in packets]
    files = [
        {
            "id": identity(document.commit, path),
            "path": path,
            "sha256": hashlib.sha256(source.encode()).hexdigest(),
            "bytes": len(source.encode()),
            "lines": len(source.splitlines()),
        }
        for path, source in sorted(sources.items())
    ]
    digest = hashlib.sha256(
        json.dumps(
            [
                document.commit,
                document.profile,
                "architecture-packets/4",
                files,
                serialized,
                [c.model_dump(mode="json") for c in document.components],
                [r.model_dump(mode="json") for r in document.relationships],
            ],
            sort_keys=True,
            ensure_ascii=False,
        ).encode()
    ).hexdigest()
    return SystemContext(
        commit=document.commit,
        scope=document.scope,
        files=files,
        context_hash=digest,
        packets=packets,
        generation_limit=9,
        bytes=sum(len(e.content.encode()) for p in packets for e in p),
        limitations=[
            "Phân tích tĩnh dùng toàn phạm vi đã đọc; AI chỉ nhận các trích đoạn dưới đây.",
            (
                "AI có thể chọn thêm trích đoạn trong danh sách file đã duyệt; "
                "tối đa tám bước đọc và một bước tổng hợp, 72.000 byte trích đoạn."
            ),
            "Không tự retry generation có chi phí chưa rõ; kết quả tĩnh vẫn được giữ.",
        ],
    )


def validate_proposal(value, preview):
    proposal = SystemProposal.model_validate(value)
    excerpts = {e.evidence.id: e for e in preview.excerpts}
    catalog = {c["id"] for c in preview.context.get("catalog", [])}
    additions = {c.id for c in proposal.components}
    if len(additions) != len(proposal.components):
        raise ValueError("architecture_duplicate_identity")
    final = preview.context.get("stage") == "synthesis"
    allowed_files = {f["id"] for f in preview.context.get("allowed_files", [])}
    if not {r.file_id for r in proposal.evidence_requests} <= allowed_files or (
        final and proposal.evidence_requests
    ):
        raise ValueError("architecture_invalid_evidence_request")
    lines = {f["id"]: f.get("lines", 0) for f in preview.context.get("allowed_files", [])}
    if any(r.line_start > max(1, lines[r.file_id]) for r in proposal.evidence_requests):
        raise ValueError("architecture_invalid_evidence_request")
    allowed_edges = set(preview.context.get("relationship_ids", []))
    for item in [*proposal.components, *proposal.relationships]:
        if not set(item.evidence_ids) <= excerpts.keys():
            raise ValueError("architecture_invalid_evidence")
        if not re.fullmatch(r"[a-z][a-z0-9_-]{0,79}", item.id):
            raise ValueError("architecture_invalid_identity")
        for field in (
            item.label,
            getattr(item, "role", ""),
            getattr(item, "condition", ""),
            getattr(item, "technology", ""),
            getattr(item, "protocol", ""),
        ):
            if field and (
                not safe_repository_text(field) or re.search(r"<[^>]+>|https?://", field)
            ):
                raise ValueError("architecture_invalid_content")
        if final and item.id not in (catalog if hasattr(item, "category") else allowed_edges):
            raise ValueError("architecture_synthesis_new_claim")
        if (
            hasattr(item, "category")
            and item.category
            in {
                "frontend",
                "backend",
                "mobile",
                "database",
                "security",
                "external",
                "infrastructure",
                "worker",
                "messaging",
            }
            and all(supporting_source(excerpts[e].evidence.path) for e in item.evidence_ids)
        ):
            raise ValueError("architecture_support_not_runtime")
        if (
            hasattr(item, "basis")
            and item.basis == "source"
            and not any(
                PurePosixPath(excerpts[e].evidence.path).suffix.lower()
                not in {
                    ".md",
                    ".rst",
                    ".txt",
                    ".json",
                    ".toml",
                    ".yaml",
                    ".yml",
                    ".xml",
                    ".tf",
                    ".gradle",
                    ".cfg",
                    ".properties",
                }
                for e in item.evidence_ids
            )
        ):
            raise ValueError("architecture_basis_mismatch")
    if any(
        e.source not in catalog | additions
        or e.target not in catalog | additions
        or e.source == e.target
        for e in proposal.relationships
    ):
        raise ValueError("architecture_unknown_reference")
    edges = {e.id for e in proposal.relationships} | allowed_edges
    if any(not set(flow.relationship_ids) <= edges for flow in proposal.flows):
        raise ValueError("architecture_unknown_flow")
    prose = [
        proposal.introduction,
        *proposal.limitations,
        *(f.label for f in proposal.flows),
        *(f.description for f in proposal.flows),
    ]
    if any(
        not safe_repository_text(field) or re.search(r"<[^>]+>|https?://", field) for field in prose
    ):
        raise ValueError("architecture_invalid_content")
    return proposal


def merge_proposal(document, proposal, excerpts, *, ordinal=0, model=None):
    from smartregression.contracts.architecture_system import SystemGroup, SystemView

    nodes = {c.id: c for c in document.components}
    edges = {e.id: e for e in document.relationships}
    proofs = {e.id: e for e in document.evidence}
    proofs.update({e.evidence.id: e.evidence for e in excerpts})
    remap = {}
    for component in proposal.components:
        key = component.id if component.id in nodes else identity("ai", str(ordinal), component.id)
        remap[component.id] = key
        existing = nodes.get(key)
        unchanged = existing and all(
            getattr(existing, field) == getattr(component, field)
            for field in ("label", "role", "technology", "category", "basis")
        )
        nodes[key] = component.model_copy(
            update={
                "id": key,
                "group_id": "group-" + component.category,
                "assessment": existing.assessment if unchanged else "inferred",
                "subsystem_id": existing.subsystem_id if existing else "",
            }
        )
    for edge in proposal.relationships:
        source, target = remap.get(edge.source, edge.source), remap.get(edge.target, edge.target)
        key = edge.id if edge.id in edges else identity("ai-edge", source, target, edge.kind)
        remap[edge.id] = key
        existing = edges.get(key)
        unchanged = existing and all(
            getattr(existing, field) == getattr(edge, field)
            for field in ("label", "kind", "condition", "protocol")
        )
        edges[key] = edge.model_copy(
            update={
                "id": key,
                "source": source,
                "target": target,
                "assessment": existing.assessment if unchanged else "inferred",
            }
        )
    groups = [
        SystemGroup(
            id="group-" + cat,
            label=label,
            category=cat,
            component_ids=[c.id for c in nodes.values() if c.category == cat],
        )
        for cat, label in CATEGORIES.items()
        if any(c.category == cat for c in nodes.values())
    ]
    views = []
    for view in document.views:
        env = "application" if view.id == "overview" else view.id
        selected = {c.id for c in nodes.values() if c.environment == env}
        views.append(
            SystemView(
                id=view.id,
                label=view.label,
                description=view.description,
                component_ids=sorted(selected),
                relationship_ids=[e.id for e in edges.values() if {e.source, e.target} <= selected],
            )
        )
    flows = document.flows + [
        f.model_copy(
            update={
                "id": identity("ai-flow", str(ordinal), f.id),
                "relationship_ids": [remap.get(e, e) for e in f.relationship_ids],
            }
        )
        for f in proposal.flows
    ]
    payload = document.model_dump() | {
        "components": list(nodes.values()),
        "relationships": list(edges.values()),
        "evidence": list(proofs.values()),
        "groups": groups,
        "views": views,
        "flows": flows,
        "introduction": proposal.introduction,
        "limitations": list(dict.fromkeys(document.limitations + proposal.limitations)),
        "origin": "nvidia" if model and model.startswith("nvidia/") else "gemini",
        "model": model,
    }
    return type(document).model_validate(payload)
