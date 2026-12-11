"""Unit & API boundary tests for Tier-1/Tier-2 Service-Level Impact Overview."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from smartregression.adapters.architecture_renderer import native_candidate
from smartregression.api.main import create_app
from smartregression.api.project_dependencies import product_csrf, project_access, verified_owner
from smartregression.application.auth import User
from smartregression.application.repository_jobs import RepositoryJobService
from smartregression.auth_config import AuthSettings
from smartregression.contracts.repository_jobs import ServiceOverviewAiSummary
from smartregression.core.architecture_system import discover_system
from smartregression.core.collaboration import ProjectAccess, extract_watch_scope_options
from smartregression.core.explorer.service_impact import (
    build_service_impact_overview,
    build_service_overview_ai_packet,
    validate_service_overview_ai_payload,
)

SHA = "8" * 40
BASE = "5" * 40


def _sample_lms_files() -> dict[str, str]:
    return {
        "docker-compose.yml": """
services:
  web-client:
    build: ./web-client
  api-gateway:
    build: ./api-gateway
    depends_on: [user-service, course-service, payment-service]
    environment:
      USER_SERVICE_URL: http://user-service:3001
      COURSE_SERVICE_URL: http://course-service:3002
      PAYMENT_SERVICE_URL: http://payment-service:3003
  user-service:
    build: ./user-service
    depends_on: [user-db-mysql, rabbitmq]
  course-service:
    build: ./course-service
    depends_on: [course-db-mysql, rabbitmq]
  payment-service:
    build: ./payment-service
    depends_on: [payment-db-mysql]
  user-db-mysql:
    image: mysql:8
  course-db-mysql:
    image: mysql:8
  payment-db-mysql:
    image: mysql:8
  rabbitmq:
    image: rabbitmq:3-management
""",
        "web-client/package.json": '{"name": "web-client", "dependencies": {"react": "^18"}}',
        "web-client/src/App.jsx": (
            'import React from "react";\n'
            'import { createRoot } from "react-dom/client";\n'
            'createRoot(document.getElementById("root")).render(React.createElement("main"));\n'
        ),
        "api-gateway/package.json": '{"name": "api-gateway", "dependencies": {"express": "^4"}}',
        "api-gateway/src/index.js": 'const express = require("express");\nconst app = express();\n',
        "user-service/package.json": (
            '{"name": "user-service", "dependencies": {"express": "^4", "amqplib": "^0.10"}}'
        ),
        "user-service/src/data/database.js": (
            'const express = require("express");\n'
            'const amqp = require("amqplib");\n'
            "const app = express();\n"
            'async function connectDb() { return amqp.connect("amqp://rabbitmq"); }\n'
            "module.exports = { app, connectDb };\n"
        ),
        "course-service/package.json": (
            '{"name": "course-service", "dependencies": {"express": "^4", "amqplib": "^0.10"}}'
        ),
        "course-service/src/routes/courses.js": (
            'const express = require("express");\n'
            'const amqp = require("amqplib");\n'
            "const app = express();\n"
            'async function listCourses() { return amqp.connect("amqp://rabbitmq"); }\n'
            "module.exports = { app, listCourses };\n"
        ),
        "payment-service/package.json": (
            '{"name": "payment-service", "dependencies": {"express": "^4"}}'
        ),
        "payment-service/src/index.js": (
            'const express = require("express");\nconst app = express();\nmodule.exports = app;\n'
        ),
    }


def _sample_commit_impact() -> dict:
    return {
        "target": SHA,
        "base": BASE,
        "changes": [
            {
                "path": "user-service/src/data/database.js",
                "change": "modified",
                "added_lines": 5,
                "removed_lines": 1,
                "changed_symbols": [
                    {"name": "connectDb", "kind": "function", "change": "modified"}
                ],
                "diff_excerpt": ["@@ -1,3 +1,5 @@", "+const poolLimit = 20;"],
            },
            {
                "path": "course-service/src/routes/courses.js",
                "change": "modified",
                "added_lines": 12,
                "removed_lines": 2,
                "changed_symbols": [
                    {"name": "listCourses", "kind": "function", "change": "modified"}
                ],
                "diff_excerpt": ["@@ -4,2 +4,6 @@", "+app.get('/courses', listCourses);"],
            },
        ],
        "impact": {
            "direct": [
                "user-service/src/services/userService.js",
                "course-service/src/server.js",
            ],
            "indirect": ["user-service/src/controllers/userController.js"],
        },
        "impacted_files": [],
    }


def test_build_service_impact_overview_maps_services_blast_radius_and_owners():
    files = _sample_lms_files()
    doc = discover_system("https://github.com/org/lms", SHA, files)
    cand, _ = native_candidate(doc, "overview")
    dir_paths = [d["path"] for d in extract_watch_scope_options(list(files.keys()))]
    participants = [
        {"display_name": "Nguyễn Tấn Huy", "watch_paths": ["user-service"]},
        {"display_name": "Trần Hùng Khánh", "watch_paths": ["api-gateway", "@service/rabbitmq"]},
        {"display_name": "Đặng Đại Việt", "watch_paths": ["payment-service"]},
    ]

    overview = build_service_impact_overview(
        commit_impact=_sample_commit_impact(),
        overview_components=cand["components"],
        overview_connections=cand["connections"],
        doc_components=doc.components,
        doc_evidence=doc.evidence,
        known_directories=dir_paths,
        participants=participants,
    )

    assert overview["architecture_ready"] is True
    changed_by_lbl = {s["label"]: s for s in overview["changed_services"]}
    assert set(changed_by_lbl) == {"user-service", "course-service"}
    assert "Database / Dữ liệu" in changed_by_lbl["user-service"]["touched_layers"]
    assert "API / Routes" in changed_by_lbl["course-service"]["touched_layers"]
    assert changed_by_lbl["user-service"]["internal_direct_count"] == 1
    assert changed_by_lbl["user-service"]["internal_indirect_count"] == 1
    assert changed_by_lbl["user-service"]["owner_names"] == ["Nguyễn Tấn Huy"]

    cross_by_lbl = {c["label"]: c for c in overview["cross_service_impacts"]}
    assert "api-gateway" in cross_by_lbl
    assert cross_by_lbl["api-gateway"]["role"] == "caller"
    assert cross_by_lbl["api-gateway"]["owner_names"] == ["Trần Hùng Khánh"]
    assert "RabbitMQ" in cross_by_lbl
    assert cross_by_lbl["RabbitMQ"]["role"] == "dependency"
    assert cross_by_lbl["RabbitMQ"]["owner_names"] == ["Trần Hùng Khánh"]

    unaffected_lbls = {u["label"] for u in overview["unaffected_services"]}
    assert "payment-service" in unaffected_lbls
    assert len(overview["graph_nodes"]) >= 4
    assert len(overview["graph_edges"]) >= 3


def test_service_impact_fallback_without_architecture_and_ai_allowlist():
    overview = build_service_impact_overview(
        commit_impact=_sample_commit_impact(),
        overview_components=None,
        overview_connections=None,
        doc_components=None,
        doc_evidence=None,
    )
    assert overview["architecture_ready"] is False
    assert {s["label"] for s in overview["changed_services"]} == {"user-service", "course-service"}
    assert overview["limitations"]

    packet, allowed = build_service_overview_ai_packet(
        overview, _sample_commit_impact(), commit_message="feat: update db pool and courses route"
    )
    assert packet["commit_message"] == "feat: update db pool and courses route"
    assert allowed == {"user-service", "course-service"}

    validated = validate_service_overview_ai_payload(
        {
            "headline": "Cập nhật kết nối DB ở user-service và route khóa học ở course-service",
            "overall_risk": "medium",
            "risk_reason": "Thay đổi chạm tầng database và endpoint chính.",
            "service_summaries": [
                {
                    "service_label": "user-service",
                    "what_changed": "Điều chỉnh giới hạn pool kết nối cơ sở dữ liệu.",
                    "impact_summary": "Ảnh hưởng tới các truy vấn người dùng và dịch vụ gọi vào.",
                    "who_should_care": "Thành viên phụ trách user-service và api-gateway.",
                },
                {
                    "service_label": "hallucinated-billing-service",
                    "what_changed": "Không tồn tại trong repo.",
                    "impact_summary": "Không tồn tại.",
                    "who_should_care": "Không ai.",
                },
            ],
            "recommended_checks": ["Kiểm tra lại luồng đăng nhập và lấy danh sách khóa học."],
            "limitations": [],
        },
        allowed,
        target_commit=SHA,
        base_commit=BASE,
        provider="NVIDIA NIM",
        model="nvidia/nemotron",
        created_at="2026-12-11T16:00:00Z",
    )
    assert [s["service_label"] for s in validated["service_summaries"]] == ["user-service"]
    assert validated["overall_risk"] == "medium"


def test_service_overview_api_allows_member_and_caches_ai_summary():
    owner_id = str(uuid4())
    member_id = str(uuid4())
    project_id = str(uuid4())
    member = User(member_id, "member@example.com", "Member A", "hash", verified=True, enabled=True)

    files = _sample_lms_files()
    doc = discover_system("https://github.com/org/lms", SHA, files)
    manifest = {
        ".system-manifest": {"tree": {"entries": [{"path": p, "kind": "file"} for p in files]}}
    }
    fake_arch = SimpleNamespace(
        store=SimpleNamespace(
            document=lambda *_a, **_kw: doc,
            records=lambda *_a, **_kw: manifest,
        )
    )
    fake_collab = SimpleNamespace(
        store=SimpleNamespace(
            participants=lambda *_a, **_kw: [
                {"display_name": "Member A", "watch_paths": ["user-service"]}
            ]
        )
    )

    ai_cache: dict[tuple, ServiceOverviewAiSummary] = {}
    ai_calls: list[str] = []

    class FakeJobStore:
        def latest_impact_result(self, _owner, _project, _commit, _base=None):
            return (_sample_commit_impact(), SHA)

        def get_service_overview_ai(self, owner, project, commit, base):
            return ai_cache.get((owner, project, commit, base or ""))

        def save_service_overview_ai(self, owner, project, commit, base, _h, _p, _m, _rid, summary):
            saved = ServiceOverviewAiSummary.model_validate(summary)
            ai_cache[(owner, project, commit, base or "")] = saved
            return saved

    def fake_ai(_sys, user_prompt, _schema):
        ai_calls.append(user_prompt)
        return {
            "headline": "Sửa kết nối DB trong user-service và API trong course-service",
            "overall_risk": "medium",
            "risk_reason": "Tác động trực tiếp tới api-gateway và RabbitMQ.",
            "service_summaries": [
                {
                    "service_label": "user-service",
                    "what_changed": "Cập nhật cấu hình pool kết nối database.",
                    "impact_summary": "api-gateway gọi HTTP/REST vào user-service cần chú ý.",
                    "who_should_care": "Member A",
                }
            ],
            "recommended_checks": ["Test luồng đăng nhập qua api-gateway -> user-service"],
            "limitations": ["Dựa trên phân tích tĩnh."],
        }

    job_service = RepositoryJobService(
        FakeJobStore(),
        projects=SimpleNamespace(get=lambda _o, _p: SimpleNamespace(id=project_id)),
        explorer=None,
        source_factory=lambda _u: None,
        parse_javascript=None,
        layout=None,
        ai_summarizer=fake_ai,
        ai_settings=SimpleNamespace(label="NVIDIA NIM", model="nvidia/nemotron", identity="nv"),
        clock=lambda: datetime(2026, 12, 11, 16, 0, tzinfo=UTC),
    )

    app = create_app(
        mode="product",
        repository_job_service=job_service,
        system_architecture_service=fake_arch,
        collaboration_service=fake_collab,
        auth_settings=AuthSettings("http://127.0.0.1:5173", b"x" * 32, True),
    )
    app.dependency_overrides[verified_owner] = lambda: member
    app.dependency_overrides[project_access] = lambda: ProjectAccess(
        project_id, owner_id, member_id, "member"
    )
    app.dependency_overrides[product_csrf] = lambda: None
    client = TestClient(app)

    # 1. Member reads deterministic Tier-1 service overview
    res = client.get(
        f"/api/v1/projects/{project_id}/changes/service-overview?commit={SHA}&base={BASE}"
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["architecture_ready"] is True
    assert body["ai_summary"] is None
    assert len(body["changed_services"]) == 2

    # 2. Member triggers 1-click AI summary (calls NVIDIA once and saves to shared cache)
    gen = client.post(
        f"/api/v1/projects/{project_id}/changes/service-overview/ai-summary",
        json={"commit": SHA, "base": BASE, "idempotency_key": "svc-ov-test-123456"},
    )
    assert gen.status_code == 200, gen.text
    assert len(ai_calls) == 1
    assert gen.json()["headline"].startswith("Sửa kết nối DB")

    # 3. Second call returns cached summary without invoking AI again
    gen2 = client.post(
        f"/api/v1/projects/{project_id}/changes/service-overview/ai-summary",
        json={"commit": SHA, "base": BASE, "idempotency_key": "svc-ov-test-654321"},
    )
    assert gen2.status_code == 200
    assert len(ai_calls) == 1

    # 4. Subsequent GET includes cached AI summary automatically
    res2 = client.get(
        f"/api/v1/projects/{project_id}/changes/service-overview?commit={SHA}&base={BASE}"
    )
    assert res2.status_code == 200
    assert res2.json()["ai_summary"]["headline"] == gen.json()["headline"]
