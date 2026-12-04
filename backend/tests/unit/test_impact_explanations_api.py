"""API and RBAC tests for Phase 2 shared per-impact AI explanations."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from smartregression.api.main import create_app
from smartregression.api.project_dependencies import product_csrf, verified_owner
from smartregression.application.auth import AuthFailure, User
from smartregression.application.repository_jobs import RepositoryJobService
from smartregression.auth_config import AuthSettings
from smartregression.contracts.diagrams import DiagramDocument
from smartregression.contracts.explorer import GraphCoverage, ImpactSummary
from smartregression.contracts.repository_jobs import (
    ChangedSymbol,
    CommitChange,
    CommitImpact,
    ImpactAiExplanation,
    ImpactCodeLine,
    ImpactedFileDetail,
    ImpactUsageSite,
)
from smartregression.core.collaboration import ProjectAccess


class FakeImpactStore:
    def __init__(self, project_id: str, owner_id: str, commit: str, base: str):
        self.project_id = project_id
        self.owner_id = owner_id
        self.commit = commit
        self.base = base
        self.saved: dict[tuple[str, str, str, str], ImpactAiExplanation] = {}
        self.report = CommitImpact(
            repository_url="https://github.com/kokoreina/smartregression-ai",
            target=commit,
            base=base,
            first_parent=True,
            merge_commit=False,
            changes=[
                CommitChange(
                    path="backend/src/app/auth.py",
                    change="modified",
                    added_lines=10,
                    removed_lines=1,
                    changed_symbols=[
                        ChangedSymbol(
                            name="AuthService.link_github",
                            kind="method",
                            change="modified",
                            line_start=20,
                            line_end=35,
                        )
                    ],
                    diff_excerpt=["@@ -20,2 +20,5 @@", "+    def link_github(self): pass"],
                    direct_dependents=["backend/src/app/mail.py"],
                    direct_impact_count=1,
                )
            ],
            impact=ImpactSummary(
                changed=["backend/src/app/auth.py"],
                direct=["backend/src/app/mail.py"],
                indirect=[],
                denominator=2,
                percentages={"changed": 50.0, "direct": 50.0, "indirect": 0.0, "potential": 100.0},
                counts={"changed": 1, "direct": 1, "indirect": 0, "potential": 2},
                unknown_changed_count=0,
                paths={
                    "backend/src/app/mail.py": [
                        "backend/src/app/auth.py",
                        "backend/src/app/mail.py",
                    ]
                },
                paths_truncated=False,
                coverage=GraphCoverage(
                    status="complete",
                    analyzed_files=["backend/src/app/auth.py", "backend/src/app/mail.py"],
                    unparsed_files=[],
                    unsupported_files=[],
                ),
                unresolved_count=0,
            ),
            evidence=[],
            diagram=DiagramDocument(
                mode="dependencies",
                title="Ảnh hưởng phụ thuộc",
                flow_kind="module_dependencies",
                repository_url="https://github.com/kokoreina/smartregression-ai",
                commit=commit,
                config_digest="0" * 64,
                nodes=[],
                edges=[],
                total_nodes=0,
                total_edges=0,
                coverage=GraphCoverage(
                    status="complete",
                    analyzed_files=["backend/src/app/auth.py", "backend/src/app/mail.py"],
                    unparsed_files=[],
                    unsupported_files=[],
                ),
                limitations=[],
            ),
            limitations=[],
            impacted_files=[
                ImpactedFileDetail(
                    path="backend/src/app/mail.py",
                    source_path="backend/src/app/auth.py",
                    relation="direct",
                    distance=1,
                    is_test=False,
                    impact_strength="low",
                    role_label="Adapter / Tích hợp ngoài",
                    role_category="adapter",
                    purpose_summary="Adapter gửi email xác thực.",
                    top_symbols=["send_mail"],
                    imported_symbols=["MailDeliveryError"],
                    matched_changed_symbols=[],
                    source_changed_symbols=["AuthService.link_github"],
                    reason_text="Chỉ import MailDeliveryError không bị sửa.",
                    suggested_check="Ưu tiên kiểm tra thấp.",
                    evidence_line=2,
                    evidence_context=[
                        ImpactCodeLine(
                            line=2,
                            text="from app.auth import MailDeliveryError",
                            highlighted=True,
                        )
                    ],
                    usage_lines=[
                        ImpactUsageSite(
                            line=6,
                            symbol="MailDeliveryError",
                            enclosing_scope="send_mail",
                            snippet="raise MailDeliveryError('smtp error')",
                        )
                    ],
                )
            ],
            hub_paths=[],
        )

    def latest_impact_result(self, owner, project, target_commit, base_commit=None):
        if owner != self.owner_id or project != self.project_id or target_commit != self.commit:
            return None
        if base_commit is not None and base_commit != self.base:
            return None
        return self.report.model_dump(mode="json"), self.base

    def list_impact_explanations(self, owner, project, target_commit, base_commit=None):
        return [
            val
            for (c, b, _, _), val in self.saved.items()
            if c == target_commit and (base_commit is None or b == (base_commit or ""))
        ]

    def get_impact_explanation(
        self, owner, project, target_commit, base_commit, source_path, impacted_path
    ):
        return self.saved.get((target_commit, base_commit or "", source_path, impacted_path))

    def save_impact_explanation(
        self,
        owner,
        project,
        target_commit,
        base_commit,
        source_path,
        impacted_path,
        context_hash,
        provider,
        model,
        ai_request_id,
        explanation,
    ):
        item = ImpactAiExplanation.model_validate(explanation)
        self.saved[(target_commit, base_commit or "", source_path, impacted_path)] = item
        return item


def _build_client(*, quota_ok: bool = True):
    owner = User(str(uuid4()), "owner@example.com", "Owner", "h", verified=True, enabled=True)
    member = User(str(uuid4()), "member@example.com", "Member", "h", verified=True, enabled=True)
    outsider = User(str(uuid4()), "out@example.com", "Outsider", "h", verified=True, enabled=True)
    project_id = str(uuid4())
    commit = "c" * 40
    base = "d" * 40
    store = FakeImpactStore(project_id, owner.id, commit, base)
    ai_calls: list[str] = []

    def fake_ai(_sys, user_prompt, _schema):
        ai_calls.append(user_prompt)
        return {
            "role_summary": "Adapter gửi email xác thực tài khoản qua SMTP.",
            "why_impacted": "File này chỉ nhập lớp ngoại lệ MailDeliveryError từ auth.py.",
            "risk_assessment": "low",
            "risk_reason": (
                "Thay đổi nằm ở AuthService.link_github, không đụng vào MailDeliveryError."
            ),
            "what_to_test": [
                "Kiểm tra nhanh test gửi email nếu thay đổi cấu trúc import của auth.py."
            ],
            "limitations": ["Giải thích dựa trên mã nguồn tĩnh, không thay thế kiểm thử thực tế."],
            "evidence_paths": [
                "backend/src/app/auth.py",
                "backend/src/app/mail.py",
                "backend/src/app/fake_hallucinated.py",
            ],
        }

    class FakeAiStore:
        def quota(self, _owner_id):
            return SimpleNamespace(
                can_request=quota_ok,
                blocked_reason=None if quota_ok else "ai_quota_exhausted",
            )

        def reserve(self, *_a, **_kw):
            return SimpleNamespace(id=uuid4()), True, 1, "default"

        def start(self, *_a, **_kw):
            return True

        def finish(self, *_a, **_kw):
            return None

    class FakeCollab:
        def resolve_access(self, actor_id: str, pid: str) -> ProjectAccess:
            if pid != project_id:
                raise AuthFailure("project_not_found", 404)
            if actor_id == owner.id:
                return ProjectAccess(pid, owner.id, actor_id, "owner")
            if actor_id == member.id:
                return ProjectAccess(pid, owner.id, actor_id, "member")
            raise AuthFailure("project_not_found", 404)

    jobs_service = RepositoryJobService(
        store,
        SimpleNamespace(get=lambda o, p: SimpleNamespace(id=p, owner_id=o)),
        SimpleNamespace(store=None),
        None,
        None,
        None,
        ai=SimpleNamespace(store=FakeAiStore()),
        ai_summarizer=fake_ai,
        ai_settings=SimpleNamespace(
            provider="nvidia",
            label="NVIDIA Nemotron",
            model="nvidia/nemotron-3.5-lightning-30b-a3b",
            identity="nvidia:nvidia/nemotron-3.5-lightning-30b-a3b",
        ),
        clock=lambda: datetime(2026, 12, 4, 12, 0, 0, tzinfo=UTC),
    )

    actor_box = {"user": owner}
    app = create_app(
        mode="product",
        repository_job_service=jobs_service,
        collaboration_service=FakeCollab(),
        auth_settings=AuthSettings("http://127.0.0.1:5173", b"k" * 32, True),
    )
    app.dependency_overrides[verified_owner] = lambda: actor_box["user"]
    app.dependency_overrides[product_csrf] = lambda: None
    return (
        TestClient(app),
        {"owner": owner, "member": member, "outsider": outsider},
        actor_box,
        project_id,
        commit,
        base,
        ai_calls,
    )


def test_owner_generates_autosaves_and_member_reads_shared_impact_explanation():
    client, users, actor_box, pid, commit, base, ai_calls = _build_client()

    # Initially empty for both owner and member
    actor_box["user"] = users["member"]
    empty = client.get(f"/api/v1/projects/{pid}/impact-explanations?commit={commit}&base={base}")
    assert empty.status_code == 200
    assert empty.json()["items"] == []

    # Member is blocked (403) from preview and generate
    preview_body = {
        "commit": commit,
        "base": base,
        "source_path": "backend/src/app/auth.py",
        "impacted_path": "backend/src/app/mail.py",
    }
    assert (
        client.post(
            f"/api/v1/projects/{pid}/impact-explanations/preview", json=preview_body
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/projects/{pid}/impact-explanations",
            json={
                **preview_body,
                "context_hash": "a" * 64,
                "allow_metadata_egress": True,
                "idempotency_key": "member-attempt-1",
            },
        ).status_code
        == 403
    )

    # Outsider gets 404
    actor_box["user"] = users["outsider"]
    assert (
        client.get(
            f"/api/v1/projects/{pid}/impact-explanations?commit={commit}&base={base}"
        ).status_code
        == 404
    )

    # Owner previews consent packet
    actor_box["user"] = users["owner"]
    prev = client.post(f"/api/v1/projects/{pid}/impact-explanations/preview", json=preview_body)
    assert prev.status_code == 200
    prev_data = prev.json()
    assert prev_data["provider"] == "NVIDIA Nemotron"
    assert prev_data["existing"] is None
    assert "backend/src/app/auth.py" in prev_data["files"]
    assert "backend/src/app/mail.py" in prev_data["files"]
    ctx_hash = prev_data["context_hash"]

    # Missing consent -> 422
    no_consent = client.post(
        f"/api/v1/projects/{pid}/impact-explanations",
        json={
            **preview_body,
            "context_hash": ctx_hash,
            "allow_metadata_egress": False,
            "idempotency_key": "owner-no-consent-1",
        },
    )
    assert no_consent.status_code == 422

    # Wrong context_hash -> 409
    bad_hash = client.post(
        f"/api/v1/projects/{pid}/impact-explanations",
        json={
            **preview_body,
            "context_hash": "0" * 64,
            "allow_metadata_egress": True,
            "idempotency_key": "owner-bad-hash-1",
        },
    )
    assert bad_hash.status_code == 409

    # Valid Owner generation -> calls AI once, strips hallucinated path, auto-saves
    gen = client.post(
        f"/api/v1/projects/{pid}/impact-explanations",
        json={
            **preview_body,
            "context_hash": ctx_hash,
            "allow_metadata_egress": True,
            "allow_excerpt_egress": True,
            "idempotency_key": "owner-gen-001",
        },
    )
    assert gen.status_code == 200
    created = gen.json()
    assert created["risk_assessment"] == "low"
    assert created["evidence_paths"] == ["backend/src/app/auth.py", "backend/src/app/mail.py"]
    assert len(ai_calls) == 1

    # Second call hits auto-saved DB cache without calling AI again!
    gen2 = client.post(
        f"/api/v1/projects/{pid}/impact-explanations",
        json={
            **preview_body,
            "context_hash": ctx_hash,
            "allow_metadata_egress": True,
            "idempotency_key": "owner-gen-002",
        },
    )
    assert gen2.status_code == 200
    assert len(ai_calls) == 1

    # Preview now exposes `existing` immediately
    prev2 = client.post(f"/api/v1/projects/{pid}/impact-explanations/preview", json=preview_body)
    assert prev2.status_code == 200
    assert prev2.json()["existing"]["role_summary"] == created["role_summary"]

    # Member reads the auto-saved shared AI explanation with 0 AI cost
    actor_box["user"] = users["member"]
    shared = client.get(f"/api/v1/projects/{pid}/impact-explanations?commit={commit}&base={base}")
    assert shared.status_code == 200
    items = shared.json()["items"]
    assert len(items) == 1
    assert items[0]["impacted_path"] == "backend/src/app/mail.py"
    assert items[0]["risk_assessment"] == "low"


def test_quota_exhausted_blocks_generation():
    client, users, actor_box, pid, commit, base, ai_calls = _build_client(quota_ok=False)
    actor_box["user"] = users["owner"]
    preview_body = {
        "commit": commit,
        "base": base,
        "source_path": "backend/src/app/auth.py",
        "impacted_path": "backend/src/app/mail.py",
    }
    prev = client.post(f"/api/v1/projects/{pid}/impact-explanations/preview", json=preview_body)
    assert prev.status_code == 200
    resp = client.post(
        f"/api/v1/projects/{pid}/impact-explanations",
        json={
            **preview_body,
            "context_hash": prev.json()["context_hash"],
            "allow_metadata_egress": True,
            "idempotency_key": "owner-quota-1",
        },
    )
    assert resp.status_code == 403
    assert resp.json()["code"] == "ai_quota_exhausted"
    assert ai_calls == []
