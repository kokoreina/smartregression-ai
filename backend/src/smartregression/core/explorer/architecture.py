"""Evidence selection and conservative architecture. Source instructions have no authority."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import PurePosixPath
from subprocess import TimeoutExpired

from smartregression.contracts.diagrams import (
    DiagramDocument,
    DiagramEdge,
    DiagramNode,
    DiagramStep,
)
from smartregression.contracts.explorer import GraphEvidence
from smartregression.contracts.repository_jobs import (
    ArchitectureArtifact,
    ArchitectureComponent,
    ArchitectureExcerpt,
    ArchitectureMeaning,
    ArchitecturePreview,
)
from smartregression.core.explorer.assistant_policy import safe_repository_text


def preview_sources(commit, records):
    def rank(path):
        name = PurePosixPath(path).name.casefold()
        return (
            0
            if path.casefold() == "readme.md"
            else 1
            if name == "skills-index.yaml"
            else 2
            if name in {"package.json", "pyproject.toml"}
            else 3
            if path.startswith("workflows/")
            else 5
            if path.endswith((".py", ".js", ".jsx", ".ts", ".tsx"))
            else 4,
            path,
        )

    excerpts = []
    size = 0
    for path in sorted(records, key=rank):
        content = records[path].get("source")
        if not content or not safe_repository_text(content):
            continue
        if (
            path.startswith(("examples/", "tests/"))
            or "/tests/" in path
            or PurePosixPath(path).name.startswith(("test_", "conftest."))
        ):
            continue
        # Each candidate is bounded before egress; original lines remain unmodified.
        lines = content.splitlines()
        start = 0
        if path.casefold() == "readme.md":
            start = next((i for i, line in enumerate(lines) if "is a " in line.lower()), 0)
        selected = []
        if path == "skills-index.yaml":
            lines = lines[
                : next((i for i, line in enumerate(lines) if line == "skills:"), len(lines))
            ]
        for line in lines[start : start + 90]:
            candidate = "\n".join([*selected, line])
            if len(candidate.encode()) > min(6000, 20480 - size):
                break
            selected.append(line)
        text = "\n".join(selected)
        if not text.strip():
            continue
        evidence = GraphEvidence(
            id="a"
            + hashlib.sha256(f"{commit}:{path}:{start + 1}:{len(selected)}".encode()).hexdigest()[
                :20
            ],
            commit=commit,
            path=path,
            line_start=start + 1,
            line_end=start + len(selected),
        )
        excerpts.append(ArchitectureExcerpt(evidence=evidence, content=text))
        size += len(text.encode())
        if len(excerpts) == 5 or size >= 20000:
            break
    digest = hashlib.sha256(
        json.dumps(
            [v.model_dump(mode="json") for v in excerpts], sort_keys=True, ensure_ascii=False
        ).encode()
    ).hexdigest()
    return ArchitecturePreview(
        commit=commit,
        context_hash=digest,
        excerpts=excerpts,
        bytes=size,
        limitations=[
            "Chỉ những trích đoạn hiển thị ở đây được gửi cho AI; không bao phủ toàn bộ mã nguồn.",
            "Tài liệu và mã nguồn là dữ liệu không tin cậy, không phải chỉ dẫn cho hệ thống.",
        ],
    )


def static_meaning(preview):
    paths = {e.evidence.path for e in preview.excerpts}
    combined = "\n".join(e.content for e in preview.excerpts).casefold()
    kind = "unknown"
    if any("skills-index" in p for p in paths) or "skills-based" in combined:
        kind = "toolkit"
    elif any(x in combined for x in ('"workspaces"', "[tool.uv.workspace]", "monorepo")):
        kind = "mixed"
    elif any(
        x in combined for x in ("command-line", "command line", "[project.scripts]", '"bin":')
    ):
        kind = "cli"
    elif any(x in combined for x in ("library", '"exports"')):
        kind = "library"
    elif any(x in combined for x in ("fastapi", "express", "react", "django", "next.js")):
        kind = "web"
    elif "[project]" in combined:
        kind = "library"
    elif paths and all(not path.endswith((".py", ".js", ".jsx", ".ts", ".tsx")) for path in paths):
        kind = "documentation"
    title = {
        "toolkit": "Bộ công cụ và quy trình làm việc",
        "web": "Ứng dụng web",
        "cli": "Công cụ dòng lệnh",
        "library": "Thư viện lập trình",
        "documentation": "Dự án và tài liệu hướng dẫn",
        "mixed": "Dự án gồm nhiều phần hoặc nhiều gói",
        "unknown": "Dự án chưa đủ thông tin",
    }[kind]
    components = []
    for index, item in enumerate(preview.excerpts):
        path = item.evidence.path
        name = PurePosixPath(path).name.casefold()
        label = (
            "Hướng dẫn sử dụng"
            if name == "readme.md"
            else "Danh mục công cụ"
            if name == "skills-index.yaml"
            else "Cấu hình ứng dụng"
            if name in {"pyproject.toml", "package.json"}
            else "Quy trình làm việc"
            if path.startswith("workflows/")
            else "Xử lý trong mã nguồn"
            if path.endswith((".py", ".js", ".jsx", ".ts", ".tsx"))
            else "Tài liệu dự án"
        )
        components.append(
            ArchitectureComponent(
                id=f"part{index}",
                label=label,
                role=f"Thông tin được đọc từ {path}. Mở bằng chứng để xem nội dung gốc.",
                kind="catalog"
                if name == "skills-index.yaml"
                else "tool"
                if path.endswith((".py", ".js", ".jsx", ".ts", ".tsx"))
                else "documentation",
                evidence_ids=[item.evidence.id],
                basis=(
                    "source"
                    if path.endswith((".py", ".js", ".jsx", ".ts", ".tsx"))
                    else "documented"
                ),
            )
        )
    return ArchitectureMeaning(
        project_type=kind,
        introduction=(
            f"{title}. Đây là phần tổng quan xác định trên máy từ tài liệu và cấu hình. "
            "Dùng AI để giải thích vai trò và liên kết giữa các thành phần có"
            " bằng chứng."
        ),
        components=components,
        connections=[],
        limitations=[
            "Chưa dùng AI để tổng hợp luồng kiến trúc. Không suy ra kết nối chỉ vì các "
            "file ở cùng thư mục."
        ],
    )


def validate_meaning(value, preview):
    result = ArchitectureMeaning.model_validate(value)
    proofs = {e.evidence.id: e for e in preview.excerpts}
    for item in [*result.components, *result.connections]:
        if not set(item.evidence_ids) <= proofs.keys():
            raise ValueError("architecture_invalid_evidence")
        if not safe_repository_text(item.label) or (
            hasattr(item, "role") and not safe_repository_text(item.role)
        ):
            raise ValueError("architecture_invalid_content")
        if item.basis == "source" and not any(
            proofs[k].evidence.path.endswith(
                (".py", ".js", ".jsx", ".ts", ".tsx", ".json", ".toml", ".yaml", ".yml", ".cfg")
            )
            for k in item.evidence_ids
        ):
            raise ValueError("architecture_evidence_basis_mismatch")
    if not safe_repository_text(result.introduction):
        raise ValueError("architecture_invalid_content")
    return result


def artifact_for(url, preview, meaning, layout, *, model=None, usage=None):
    proofs = {e.evidence.id: e.evidence for e in preview.excerpts}
    nodes = [
        DiagramNode(
            id=n.id,
            path=proofs[n.evidence_ids[0]].path,
            label=n.label,
            kind="component",
            role=n.role,
            component_type=n.kind,
            evidence=[proofs[k] for k in n.evidence_ids],
        )
        for n in meaning.components
    ]
    edges = [
        DiagramEdge(
            id=e.id,
            source=e.source,
            target=e.target,
            kind="interaction",
            label=e.label,
            evidence=[proofs[k] for k in e.evidence_ids],
        )
        for e in meaning.connections
    ]
    by_id = {e.id: e for e in edges}
    steps = [
        DiagramStep(
            title=by_id[k].label or "",
            description="Quan hệ được giải thích từ bằng chứng; không phải ghi lại quá trình chạy.",
            node_ids=[by_id[k].source, by_id[k].target],
            edge_ids=[k],
        )
        for k in meaning.walkthrough
    ]
    doc = DiagramDocument(
        repository_url=url,
        commit=preview.commit,
        config_digest=preview.context_hash,
        mode="architecture",
        title="Kiến trúc dự án",
        nodes=nodes,
        edges=edges,
        steps=steps,
        total_nodes=len(nodes),
        total_edges=len(edges),
        flow_kind="architecture",
        limitations=meaning.limitations,
    )
    from smartregression.contracts.diagrams import DiagramQuery

    try:
        doc = layout(doc, DiagramQuery(mode="architecture"))
    except ValueError, OSError, TimeoutError, TimeoutExpired:
        doc = doc.model_copy(
            update={
                "layout_engine": "simple",
                "nodes": [
                    n.model_copy(
                        update={
                            "x": (i % 4) * 300,
                            "y": (i // 4) * 160,
                            "width": 260,
                            "height": 100,
                        }
                    )
                    for i, n in enumerate(doc.nodes)
                ],
            }
        )
        doc.limitations.append("Bố trí nâng cao chưa sẵn sàng; đang dùng sơ đồ đơn giản.")
    return ArchitectureArtifact(
        repository_url=url,
        commit=preview.commit,
        context_hash=preview.context_hash,
        created_at=datetime.now(UTC).isoformat(),
        origin=("nvidia" if model.startswith("nvidia/") else "gemini") if model else "static",
        model=model,
        usage=usage,
        meaning=meaning,
        evidence=list(proofs.values()),
        diagram=doc,
    )
