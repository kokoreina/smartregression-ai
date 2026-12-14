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


def test_single_service_ai_packet_fits_nvidia_byte_budget_without_tokenizer():
    import json

    from smartregression.adapters.llm.nvidia import NvidiaProvider
    from smartregression.core.explorer.service_impact import (
        build_single_service_ai_packet,
        validate_single_service_ai_payload,
    )

    files = _sample_lms_files()
    doc = discover_system("https://github.com/org/lms", SHA, files)
    huge_changes = [
        {
            "path": f"user-service/src/mod_{i}.js",
            "change": "modified",
            "added_lines": 45,
            "removed_lines": 12,
            "changed_symbols": [
                {"name": f"updateUserRecord_{i}"},
                {"name": f"validatePayload_{i}"},
            ],
            "diff_excerpt": [
                (
                    f"+ function updateUser_{i}(payload) {{ "
                    f"return db.query('SELECT * FROM users WHERE id = ' + payload.id "
                    f"+ '{'x' * 70}'); }}"
                )
                for _ in range(12)
            ],
        }
        for i in range(25)
    ]
    commit_impact = {
        "target": SHA,
        "base": BASE,
        "changes": huge_changes,
        "impacted": [
            {
                "path": "user-service/src/server.js",
                "relation": "direct",
                "distance": 1,
                "source_path": "user-service/src/mod_0.js",
            }
        ],
    }
    cand, _ = native_candidate(doc, "overview")
    dir_paths = [
        d["path"]
        for d in extract_watch_scope_options(list(files.keys()) + [c["path"] for c in huge_changes])
    ]
    overview = build_service_impact_overview(
        commit_impact=commit_impact,
        overview_components=cand["components"],
        overview_connections=cand["connections"],
        doc_components=doc.components,
        doc_evidence=doc.evidence,
        known_directories=dir_paths,
        participants=[{"display_name": "Member A", "watch_paths": ["user-service"]}],
    )
    user_svc_id = next(
        s["id"] for s in overview["changed_services"] if s["label"] == "user-service"
    )
    packet, svc_label = build_single_service_ai_packet(
        overview,
        commit_impact,
        user_svc_id,
        commit_message="feat: refactor user-service query pool and validation across 25 modules",
    )
    assert svc_label == "user-service"

    # Verify directly against NvidiaProvider.count_structured() with tokenizer_path=None
    provider = NvidiaProvider("synthetic-nvidia-test-key", tokenizer_path=None)
    schema = {
        "type": "object",
        "additionalProperties": False,
        "required": [
            "overall_risk",
            "headline",
            "what_changed",
            "impact_detail",
            "who_should_care",
            "recommended_checks",
            "limitations",
        ],
        "properties": {
            "overall_risk": {"type": "string", "enum": ["high", "medium", "low"]},
            "headline": {"type": "string", "minLength": 4, "maxLength": 320},
            "what_changed": {"type": "string", "minLength": 4, "maxLength": 700},
            "impact_detail": {"type": "string", "minLength": 4, "maxLength": 800},
            "who_should_care": {"type": "string", "maxLength": 320},
            "recommended_checks": {
                "type": "array",
                "maxItems": 6,
                "items": {"type": "string", "maxLength": 320},
            },
            "limitations": {
                "type": "array",
                "maxItems": 4,
                "items": {"type": "string", "maxLength": 320},
            },
        },
    }
    body = {
        "model": "models/" + provider.settings.model,
        "systemInstruction": {
            "parts": [
                {
                    "text": (
                        "Bạn là kỹ sư kiến trúc Microservices giải thích sâu bằng tiếng Việt "
                        "dễ hiểu cho 1 service cụ thể trong commit. Trả về đúng JSON hợp lệ."
                    )
                }
            ]
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": json.dumps(packet, ensure_ascii=False, separators=(",", ":"))}],
            }
        ],
        "generationConfig": {
            "temperature": 0,
            "maxOutputTokens": 1800,
            "responseMimeType": "application/json",
            "responseJsonSchema": schema,
        },
    }
    estimated_bytes = provider.count_structured(body)
    assert estimated_bytes <= 8192, f"Packet exceeded NVIDIA 8192-byte cap: {estimated_bytes}"

    validated = validate_single_service_ai_payload(
        {
            "overall_risk": "high",
            "headline": "Tái cấu trúc truy vấn người dùng trên 25 module của user-service",
            "what_changed": "Cập nhật hàm updateUserRecord và validatePayload trong user-service.",
            "impact_detail": "Ảnh hưởng trực tiếp tới api-gateway và user-db-mysql.",
            "who_should_care": "Member A (phụ trách user-service)",
            "recommended_checks": ["Chạy test hồi quy API đăng nhập và cập nhật hồ sơ."],
            "limitations": [],
        },
        service_id=user_svc_id,
        service_label=svc_label,
        target_commit=SHA,
        base_commit=BASE,
        provider="NVIDIA NIM",
        model=provider.settings.model,
        created_at="2026-12-12T14:00:00Z",
    )
    assert validated["service_id"] == user_svc_id
    assert validated["overall_risk"] == "high"
    assert len(validated["limitations"]) == 1


def test_service_deep_ai_endpoint_caches_per_service_and_loads_in_overview():
    from smartregression.contracts.repository_jobs import ServiceDeepAiExplanation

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

    deep_cache: dict[tuple, ServiceDeepAiExplanation] = {}
    ai_calls: list[str] = []

    class FakeJobStore:
        def latest_impact_result(self, _owner, _project, _commit, _base=None):
            return (_sample_commit_impact(), SHA)

        def list_service_deep_ai(self, owner, project, commit, base):
            return {
                k[4]: v
                for k, v in deep_cache.items()
                if k[:4] == (owner, project, commit, base or "")
            }

        def get_service_deep_ai(self, owner, project, commit, base, service_id):
            return deep_cache.get((owner, project, commit, base or "", service_id))

        def save_service_deep_ai(
            self, owner, project, commit, base, service_id, _h, _p, _m, _rid, explanation
        ):
            saved = ServiceDeepAiExplanation.model_validate(explanation)
            deep_cache[(owner, project, commit, base or "", service_id)] = saved
            return saved

    def fake_ai(_sys, user_prompt, _schema):
        ai_calls.append(user_prompt)
        return {
            "overall_risk": "medium",
            "headline": "Thay đổi pool DB trong user-service ảnh hưởng các route xác thực",
            "what_changed": "Điều chỉnh cấu hình kết nối database trong user-service.",
            "impact_detail": "api-gateway gọi HTTP/REST vào user-service cần kiểm tra độ trễ.",
            "who_should_care": "Member A",
            "recommended_checks": ["Kiểm tra đăng nhập và đồng bộ user."],
            "limitations": [],
        }

    job_service = RepositoryJobService(
        FakeJobStore(),
        projects=SimpleNamespace(get=lambda _o, _p: SimpleNamespace(id=project_id)),
        explorer=None,
        source_factory=lambda _u: None,
        parse_javascript=None,
        layout=None,
        ai_summarizer=fake_ai,
        ai_settings=SimpleNamespace(
            label="NVIDIA NIM", model="qwen/qwen3.5-397b-a17b", identity="nv"
        ),
        clock=lambda: datetime(2026, 12, 12, 14, 0, tzinfo=UTC),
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

    res = client.get(
        f"/api/v1/projects/{project_id}/changes/service-overview?commit={SHA}&base={BASE}"
    )
    assert res.status_code == 200
    user_svc_id = next(
        s["id"] for s in res.json()["changed_services"] if s["label"] == "user-service"
    )

    # 1. Generate deep AI for user-service
    gen = client.post(
        f"/api/v1/projects/{project_id}/changes/service-overview/service-ai",
        json={
            "commit": SHA,
            "base": BASE,
            "service_id": user_svc_id,
            "idempotency_key": "svc-deep-test-123456",
        },
    )
    assert gen.status_code == 200, gen.text
    assert len(ai_calls) == 1
    assert gen.json()["service_id"] == user_svc_id
    assert gen.json()["service_label"] == "user-service"

    # 2. Second request hits cache without calling AI again
    gen2 = client.post(
        f"/api/v1/projects/{project_id}/changes/service-overview/service-ai",
        json={
            "commit": SHA,
            "base": BASE,
            "service_id": user_svc_id,
            "idempotency_key": "svc-deep-test-654321",
        },
    )
    assert gen2.status_code == 200
    assert len(ai_calls) == 1

    # 3. GET overview now includes service_ai_explanations[user_svc_id]
    res2 = client.get(
        f"/api/v1/projects/{project_id}/changes/service-overview?commit={SHA}&base={BASE}"
    )
    assert res2.status_code == 200
    assert user_svc_id in res2.json()["service_ai_explanations"]
    assert res2.json()["service_ai_explanations"][user_svc_id]["headline"] == gen.json()["headline"]


def test_evidence_graded_filtering_prunes_false_positives_and_matches_endpoints():
    from types import SimpleNamespace as NS

    from smartregression.core.explorer.service_impact import (
        build_single_service_ai_packet,
        validate_single_service_ai_payload,
    )

    overview_components = [
        {"id": "web", "label": "web-client", "type": "frontend", "sublabel": "React"},
        {
            "id": "nginx",
            "label": "nginx-load-balancer",
            "type": "infrastructure",
            "sublabel": "Nginx",
        },
        {"id": "course", "label": "course-service", "type": "backend", "sublabel": "Express"},
        {"id": "exam", "label": "exam-service", "type": "backend", "sublabel": ".NET"},
        {"id": "course-db", "label": "course-db-mysql", "type": "database", "sublabel": "MySQL"},
        {
            "id": "chatbot",
            "label": "external-ai-chatbot-mock",
            "type": "external",
            "sublabel": "HTTP",
        },
    ]
    overview_connections = [
        {"id": "e1", "from": "nginx", "to": "web", "label": "HTTP/proxy"},
        {"id": "e2", "from": "web", "to": "nginx", "label": "HTTPS"},
        {"id": "e3", "from": "exam", "to": "course", "label": "HTTP/REST"},
        {"id": "e4", "from": "course", "to": "course-db", "label": "SQL"},
        {"id": "e5", "from": "course", "to": "chatbot", "label": "HTTP/REST"},
    ]
    doc_components = [
        NS(
            id="web",
            label="web-client",
            category="frontend",
            technology="React",
            evidence_ids=["ev-web"],
        ),
        NS(
            id="nginx",
            label="nginx-load-balancer",
            category="infrastructure",
            technology="Nginx",
            evidence_ids=["ev-ng"],
        ),
        NS(
            id="course",
            label="course-service",
            category="backend",
            technology="Express",
            evidence_ids=["ev-db"],
        ),
        NS(
            id="exam",
            label="exam-service",
            category="backend",
            technology=".NET",
            evidence_ids=["ev-exam"],
        ),
        NS(
            id="course-db",
            label="course-db-mysql",
            category="database",
            technology="MySQL",
            evidence_ids=["ev-db"],
        ),
        NS(
            id="chatbot",
            label="external-ai-chatbot-mock",
            category="external",
            technology="HTTP",
            evidence_ids=["ev-bot"],
        ),
    ]
    doc_evidence = [
        NS(id="ev-web", path="web-client/package.json", line_start=1),
        NS(id="ev-ng", path="nginx/nginx.conf", line_start=1),
        NS(id="ev-db", path="course-service/src/data/database.js", line_start=8),
        NS(id="ev-bot", path="course-service/src/services/aiChatbot.js", line_start=12),
        NS(id="ev-exam", path="exam-service/Services/CourseClient.cs", line_start=24),
    ]
    doc_relationships = [
        NS(source="nginx", target="web", evidence_ids=["ev-ng"]),
        NS(source="web", target="nginx", evidence_ids=["ev-web"]),
        NS(source="exam", target="course", evidence_ids=["ev-exam"]),
        NS(source="course", target="course-db", evidence_ids=["ev-db"]),
        NS(source="course", target="chatbot", evidence_ids=["ev-bot"]),
    ]
    source_texts = {
        "course-service/src/routes/courseRoutes.js": (
            'const router = require("express").Router();\n'
            'router.get("/api/courses/:id", getCourse);\n'
        ),
        "exam-service/Services/CourseClient.cs": (
            'var resp = await _http.GetAsync("http://course-service:3002/api/courses/" + id);\n'
        ),
    }

    # Case 1: web-client edits ONLY JSX + CSS (contained), course-service edits database.js
    # affecting courseRoutes.js (NOT aiChatbot.js)
    commit_impact = {
        "target": SHA,
        "base": BASE,
        "changes": [
            {
                "path": "web-client/src/pages/InstructorCourseDraft.jsx",
                "change": "modified",
                "added_lines": 1,
                "removed_lines": 0,
                "changed_symbols": [{"name": "InstructorCourseDraft"}],
            },
            {
                "path": "web-client/src/styles/global.css",
                "change": "modified",
                "added_lines": 2,
                "removed_lines": 0,
                "changed_symbols": [],
            },
            {
                "path": "course-service/src/data/database.js",
                "change": "modified",
                "added_lines": 1,
                "removed_lines": 0,
                "changed_symbols": [],
            },
        ],
        "impact": {
            "direct": ["course-service/src/routes/courseRoutes.js"],
            "indirect": [],
        },
        "impacted_files": [],
    }
    overview = build_service_impact_overview(
        commit_impact=commit_impact,
        overview_components=overview_components,
        overview_connections=overview_connections,
        doc_components=doc_components,
        doc_evidence=doc_evidence,
        doc_relationships=doc_relationships,
        source_texts=source_texts,
        known_directories=["web-client", "nginx", "course-service", "exam-service"],
    )

    changed_by_lbl = {s["label"]: s for s in overview["changed_services"]}
    assert changed_by_lbl["web-client"]["boundary_scope"] == "contained"
    assert changed_by_lbl["course-service"]["boundary_scope"] == "boundary"
    assert "/api/courses/:id" in changed_by_lbl["course-service"]["impacted_endpoints"]

    cross_by_lbl = {c["label"]: c for c in overview["cross_service_impacts"]}
    # False positives pruned: nginx (UI-only web edit) and external chatbot (untouched file)
    assert "nginx-load-balancer" not in cross_by_lbl
    assert "external-ai-chatbot-mock" not in cross_by_lbl
    # True positives kept with HIGH confidence & 2-sided evidence chain!
    assert cross_by_lbl["exam-service"]["confidence"] == "high"
    assert "/api/courses/:id" in cross_by_lbl["exam-service"]["matched_endpoints"]
    assert any("CourseClient.cs" in line for line in cross_by_lbl["exam-service"]["evidence_chain"])
    assert cross_by_lbl["course-db-mysql"]["confidence"] == "high"
    assert any(
        "database.js:8" in line for line in cross_by_lbl["course-db-mysql"]["evidence_chain"]
    )

    # Case 2: AI packet never leaks internal hash IDs & validator strips accidental hashes
    packet, lbl = build_single_service_ai_packet(overview, commit_impact, "exam")
    assert lbl == "exam-service"
    assert "service_id" not in packet
    assert packet["confidence"] == "high"
    assert "/api/courses/:id" in packet["matched_endpoints"]

    cleaned = validate_single_service_ai_payload(
        {
            "overall_risk": "medium",
            "headline": "Service exam-service (s65788e14a6f5bd59d2a06bb) gọi course-service",
            "what_changed": "exam-service (s65788e14a6f5bd59d2a06bb) không sửa code trực tiếp.",
            "impact_detail": "Khớp endpoint /api/courses/:id khi course-service đổi charset DB.",
            "who_should_care": "Nhóm phụ trách exam-service",
            "recommended_checks": ["Test lấy chi tiết khóa học từ exam-service"],
            "limitations": [],
        },
        service_id="s65788e14a6f5bd59d2a06bb",
        service_label="exam-service",
        target_commit=SHA,
        base_commit=BASE,
        provider="NVIDIA NIM",
        model="nvidia/nemotron",
        created_at="2026-12-12T15:00:00Z",
    )
    assert "s65788e14a6f5bd59d2a06bb" not in cleaned["headline"]
    assert "s65788e14a6f5bd59d2a06bb" not in cleaned["what_changed"]


def test_m3_sanitize_strips_cjk_hangul_and_internal_hash_ids():
    from smartregression.core.explorer.service_impact import (
        sanitize_service_ai_text,
        sanitize_service_deep_ai_dict,
    )

    assert sanitize_service_ai_text("hỗ trợ đa어 ngữ rất đúng而") == "hỗ trợ đa ngữ rất đúng"
    assert (
        sanitize_service_ai_text("Service exam-service (s65788e14a6f5bd59d2a06bb) gọi API")
        == "Service exam-service gọi API"
    )

    legacy = {
        "service_id": "s65788e14a6f5bd59d2a06bb",
        "service_label": "exam-service",
        "target_commit": SHA,
        "base_commit": BASE,
        "overall_risk": "medium",
        "headline": "exam-service (s65788e14a6f5bd59d2a06bb) bị tác động đa어 ngữ",
        "what_changed": "Không sửa trực tiếp mà nhận ảnh hưởng đúng而 từ course-service.",
        "impact_detail": "Gọi HTTP/REST vào course-service (s65788e14a6f5bd59d2a06bb).",
        "who_should_care": "Team exam-service",
        "recommended_checks": ["Kiểm tra encoding đa어 ngữ trên exam-service"],
        "limitations": [],
        "provider": "NVIDIA NIM",
        "model": "nvidia/nemotron",
        "created_at": "2026-12-12T15:00:00Z",
    }
    cleaned = sanitize_service_deep_ai_dict(legacy)
    assert "s65788e14a6f5bd59d2a06bb" not in cleaned["headline"]
    assert "어" not in cleaned["headline"]
    assert "而" not in cleaned["what_changed"]
    assert "s65788e14a6f5bd59d2a06bb" not in cleaned["impact_detail"]
    assert "어" not in cleaned["recommended_checks"][0]


def test_c1_list_impact_explanations_excludes_service_keys_and_skips_malformed(monkeypatch):
    from contextlib import contextmanager

    from smartregression.adapters.storage import repository_job_store as rjs

    executed: list[tuple[str, dict]] = []

    class FakeResult:
        def __init__(self, rows):
            self._rows = rows

        def mappings(self):
            return self

        def all(self):
            return self._rows

    valid_file_expl = {
        "source_path": "a.js",
        "impacted_path": "b.js",
        "target_commit": SHA,
        "base_commit": BASE,
        "role_summary": "File b.js xử lý gọi hàm từ a.js",
        "why_impacted": "b.js import trực tiếp hàm đã đổi trong a.js",
        "risk_assessment": "medium",
        "risk_reason": "Thay đổi tham số có thể ảnh hưởng đường gọi chính",
        "what_to_test": ["Chạy test b.js"],
        "limitations": [],
        "evidence_paths": ["a.js", "b.js"],
        "provider": "NVIDIA NIM",
        "model": "nvidia/nemotron",
        "created_at": "2026-12-12T15:00:00Z",
    }
    service_ai_row = {
        "service_id": "s65788e14a6f5bd59d2a06bb",
        "service_label": "exam-service",
        "overall_risk": "medium",
        "headline": "Row cấp service không khớp ImpactAiExplanation",
    }

    class FakeTx:
        def __init__(self, _conn):
            pass

        def get(self, _owner, _project):
            return SimpleNamespace(id="proj-1")

        def execute(self, sql, **params):
            executed.append((sql, params))
            return FakeResult([{"explanation": valid_file_expl}, {"explanation": service_ai_row}])

    @contextmanager
    def fake_tx(_engine):
        yield object()

    monkeypatch.setattr(rjs, "database_transaction", fake_tx)
    monkeypatch.setattr(rjs, "BoundProjectStore", FakeTx)

    store = rjs.PostgresRepositoryJobStore(engine=object())
    out_with_base = store.list_impact_explanations("owner-1", "proj-1", SHA, BASE)
    out_without_base = store.list_impact_explanations("owner-1", "proj-1", SHA, None)

    assert len(out_with_base) == 1
    assert out_with_base[0].source_path == "a.js"
    assert len(out_without_base) == 1
    assert len(executed) == 2
    for sql, params in executed:
        assert "source_path NOT IN (:svc_key, :svc_deep_key)" in sql
        assert params["svc_key"] == rjs.SERVICE_OVERVIEW_CACHE_KEY
        assert params["svc_deep_key"] == rjs.SERVICE_DEEP_AI_SOURCE_KEY


def test_m3_service_deep_ai_force_bypasses_cache():
    from smartregression.contracts.repository_jobs import ServiceDeepAiExplanation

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
    fake_collab = SimpleNamespace(store=SimpleNamespace(participants=lambda *_a, **_kw: []))

    deep_cache: dict[tuple, ServiceDeepAiExplanation] = {}
    ai_calls: list[int] = []

    class FakeJobStore:
        def latest_impact_result(self, _owner, _project, _commit, _base=None):
            return (_sample_commit_impact(), SHA)

        def list_service_deep_ai(self, owner, project, commit, base):
            return {
                k[4]: v
                for k, v in deep_cache.items()
                if k[:4] == (owner, project, commit, base or "")
            }

        def get_service_deep_ai(self, owner, project, commit, base, service_id):
            return deep_cache.get((owner, project, commit, base or "", service_id))

        def save_service_deep_ai(
            self, owner, project, commit, base, service_id, _h, _p, _m, _rid, explanation
        ):
            saved = ServiceDeepAiExplanation.model_validate(explanation)
            deep_cache[(owner, project, commit, base or "", service_id)] = saved
            return saved

    def fake_ai(_sys, _user_prompt, _schema):
        ai_calls.append(len(ai_calls) + 1)
        return {
            "overall_risk": "low",
            "headline": f"Lần tạo AI số {len(ai_calls)} cho user-service",
            "what_changed": "Sửa cấu hình kết nối database.",
            "impact_detail": "Ảnh hưởng cục bộ trong user-service.",
            "who_should_care": "Nhóm phụ trách user-service",
            "recommended_checks": ["Kiểm tra đăng nhập."],
            "limitations": [],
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
        clock=lambda: datetime(2026, 12, 13, 6, 30, tzinfo=UTC),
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

    res = client.get(
        f"/api/v1/projects/{project_id}/changes/service-overview?commit={SHA}&base={BASE}"
    )
    user_svc_id = next(
        s["id"] for s in res.json()["changed_services"] if s["label"] == "user-service"
    )

    first = client.post(
        f"/api/v1/projects/{project_id}/changes/service-overview/service-ai",
        json={
            "commit": SHA,
            "base": BASE,
            "service_id": user_svc_id,
            "idempotency_key": "svc-force-test-0001",
        },
    )
    assert first.status_code == 200
    assert len(ai_calls) == 1

    cached = client.post(
        f"/api/v1/projects/{project_id}/changes/service-overview/service-ai",
        json={
            "commit": SHA,
            "base": BASE,
            "service_id": user_svc_id,
            "idempotency_key": "svc-force-test-0002",
        },
    )
    assert cached.status_code == 200
    assert len(ai_calls) == 1

    forced = client.post(
        f"/api/v1/projects/{project_id}/changes/service-overview/service-ai",
        json={
            "commit": SHA,
            "base": BASE,
            "service_id": user_svc_id,
            "force": True,
            "idempotency_key": "svc-force-test-0003",
        },
    )
    assert forced.status_code == 200
    assert len(ai_calls) == 2
    assert "Lần tạo AI số 2" in forced.json()["headline"]


def test_auto_parent_lookup_ignores_stale_custom_base_cache():
    from smartregression.contracts.repository_jobs import RepositoryJob, RepositoryJobInput

    parent_sha = "5" * 40
    stale_base_sha = "c" * 40
    target_sha = "8" * 40
    repo_url = "https://github.com/org/lms"
    parent_job_id = uuid4()
    project_uuid = uuid4()
    parent_job = RepositoryJob(
        id=parent_job_id,
        project_id=project_uuid,
        operation="changes",
        commit=target_sha,
        base=parent_sha,
        status="completed",
        phase="done",
        processed=10,
        total=10,
        result={
            "schema_version": "1.0.0",
            "repository_url": repo_url,
            "base": parent_sha,
            "target": target_sha,
            "merge_commit": False,
            "first_parent": True,
            "changes": [],
            "impact": {
                "changed": [],
                "direct": [],
                "indirect": [],
                "paths": {},
                "denominator": 0,
                "percentages": {"changed": 0.0, "direct": 0.0, "indirect": 0.0},
                "counts": {"changed": 0, "direct": 0, "indirect": 0},
                "unknown_changed_count": 0,
                "unresolved_count": 0,
                "coverage": {
                    "status": "complete",
                    "analyzed_files": [],
                    "unparsed_files": [],
                    "unsupported_files": [],
                },
            },
            "diagram": {
                "schema_version": "1.0.0",
                "repository_url": repo_url,
                "commit": target_sha,
                "config_digest": "a" * 64,
                "mode": "dependencies",
                "flow_kind": "module_dependencies",
                "title": "Test",
                "nodes": [],
                "edges": [],
                "total_nodes": 0,
                "total_edges": 0,
                "coverage": {
                    "status": "complete",
                    "analyzed_files": [],
                    "unparsed_files": [],
                    "unsupported_files": [],
                },
                "limitations": [],
            },
            "evidence": [],
            "limitations": [],
        },
    )
    stale_job = RepositoryJob(
        id=uuid4(),
        project_id=project_uuid,
        operation="changes",
        commit=target_sha,
        base=stale_base_sha,
        status="completed",
        phase="done",
        processed=10,
        total=10,
        result={},
    )

    seen_bases: list[str | None] = []

    class FakeStore:
        def find_cached_changes_job(self, _o, _p, _commit, _repo, base=None):
            seen_bases.append(base)
            if base == parent_sha:
                return parent_job
            return stale_job

        def create(self, *_a, **_kw):
            raise AssertionError("Should hit cached parent job instead of creating a new job")

    class FakeSource:
        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

        def commit_info(self, _sha):
            return SimpleNamespace(parents=[parent_sha])

    svc = RepositoryJobService(
        FakeStore(),
        projects=SimpleNamespace(get=lambda _o, _p: SimpleNamespace(repository_url=repo_url)),
        explorer=None,
        source_factory=lambda _u: FakeSource(),
        parse_javascript=None,
        layout=None,
    )

    cached = svc.cached_changes("o1", str(project_uuid), target_sha, base=None)
    assert cached.available is True
    assert cached.impact is not None
    assert cached.impact.base == parent_sha

    job, created = svc.create(
        "o1",
        str(project_uuid),
        RepositoryJobInput(
            operation="changes",
            commit=target_sha,
            idempotency_key="auto-parent-check-123",
        ),
    )
    assert created is False
    assert job.id == parent_job_id
    assert seen_bases == [parent_sha, parent_sha]
