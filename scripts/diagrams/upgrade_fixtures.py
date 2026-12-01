"""Synthetic browser fixtures with real parser, comparison and Archify coordinates."""

import json
from pathlib import Path
from types import SimpleNamespace

from backend.tests.unit.test_repository_jobs_unit import URL, A, B, service, snapshot

from smartregression.adapters.diagram_layout import ArchifyLayout
from smartregression.contracts.repository_jobs import ArchitectureMeaning
from smartregression.core.explorer.architecture import artifact_for, preview_sources


def main():
    preview = preview_sources(
        B,
        {
            "README.md": {
                "source": "# Example web application\nUsers open the browser, "
                "send an API request and receive saved data."
            },
            "app.py": {"source": "def handle(request):\n    return storage.read()\n"},
            "client.js": {"source": 'export function load() { return fetch("/api"); }'},
        },
    )
    refs = {p.evidence.path: p.evidence.id for p in preview.excerpts}
    meaning = ArchitectureMeaning.model_validate(
        {
            "project_type": "web",
            "introduction": "Dự án minh họa gồm giao diện người dùng và phần xử lý yêu cầu. "
            "Dữ liệu được đọc để trả kết quả. Đây là fixture kiểm thử tổng hợp.",
            "components": [
                {
                    "id": "user",
                    "label": "Người sử dụng",
                    "role": "Mở ứng dụng và gửi yêu cầu.",
                    "kind": "user",
                    "evidence_ids": [refs["README.md"]],
                    "basis": "documented",
                },
                {
                    "id": "ui",
                    "label": "Giao diện sử dụng",
                    "role": "Nhận thao tác và gửi yêu cầu tới phần xử lý.",
                    "kind": "frontend",
                    "evidence_ids": [refs["client.js"]],
                    "basis": "source",
                },
                {
                    "id": "api",
                    "label": "Xử lý yêu cầu",
                    "role": "Đọc dữ liệu rồi trả kết quả cho giao diện.",
                    "kind": "backend",
                    "evidence_ids": [refs["app.py"]],
                    "basis": "source",
                },
            ],
            "connections": [
                {
                    "id": "open",
                    "source": "user",
                    "target": "ui",
                    "label": "Mở ứng dụng",
                    "evidence_ids": [refs["README.md"]],
                    "basis": "documented",
                },
                {
                    "id": "request",
                    "source": "ui",
                    "target": "api",
                    "label": "Gửi yêu cầu",
                    "evidence_ids": [refs["client.js"]],
                    "basis": "source",
                },
            ],
            "walkthrough": ["open", "request"],
            "limitations": ["Fixture tổng hợp, không phải kết quả đọc repository thật."],
        }
    )
    artifact = artifact_for(URL, preview, meaning, ArchifyLayout())
    old = snapshot(A, {"a.py": "import b\n", "b.py": "import c\n", "c.py": "value=1\n"})
    new = snapshot(B, {"a.py": "import b\n", "b.py": "import c\n", "c.py": "value=2\n"}, "f")
    s = service()
    s.layout = ArchifyLayout()
    comparison = s.compare("owner", "project", SimpleNamespace(commit=B, base=A), new, old)
    output = {
        "artifact": artifact.model_dump(mode="json"),
        "preview": preview.model_dump(mode="json"),
        "impact": comparison.model_dump(mode="json"),
    }
    Path("frontend/tests/fixtures/repository-upgrade.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2), "utf-8"
    )
    print("Generated real parser/layout synthetic upgrade fixtures.")


if __name__ == "__main__":
    main()
