"""Unit tests for Phase 1 static impact explanations, prioritization, hubs & AI validation."""

from __future__ import annotations

import pytest

from smartregression.contracts.repository_jobs import ChangedSymbol, CommitChange
from smartregression.core.explorer.graph import build_graph, impact
from smartregression.core.explorer.impact_explanations import (
    REDACTED_PLACEHOLDER,
    build_impact_edge_facts,
    build_impact_explanations,
    describe_file_role,
    extract_code_context,
    validate_impact_ai_explanation,
)
from smartregression.core.explorer.parsing import ParsedFile
from smartregression.core.explorer.python import parse_python


def _noop_js(_source: str) -> ParsedFile:
    return ParsedFile()


def test_describe_file_role_extracts_docstring_symbols_and_redacts_secrets():
    src = (
        '"""SMTP mail adapter for account verification emails."""\n'
        "class GmailMailer:\n"
        "    def send(self):\n"
        "        return True\n"
        "def send_verification():\n"
        "    return GmailMailer()\n"
    )
    info = describe_file_role(
        "backend/src/smartregression/adapters/account_mail.py",
        src,
        parse_python(src),
    )
    assert info.role_label == "Adapter / Tích hợp ngoài"
    assert info.role_category == "adapter"
    assert info.is_test is False
    assert "SMTP mail adapter" in info.purpose_summary
    assert "GmailMailer" in info.top_symbols
    assert "send_verification" in info.top_symbols

    # Fallback summary from symbols when no docstring exists
    no_doc = "class AuthRouter:\n    pass\ndef login_route():\n    return 1\n"
    info_no_doc = describe_file_role(
        "backend/src/smartregression/api/routes/auth.py",
        no_doc,
        parse_python(no_doc),
    )
    assert info_no_doc.role_label == "API Endpoint"
    assert "AuthRouter" in info_no_doc.purpose_summary
    assert "login_route" in info_no_doc.purpose_summary

    # Secret inside docstring/source must never leak into purpose_summary or code context
    secret_src = (
        '"""Secret token github_pat_11ABCDEFGH0123456789_abcdefghijklmnopqrstuvwxyz0123456789."""\n'
        'KEY = "github_pat_11ABCDEFGH0123456789_abcdefghijklmnopqrstuvwxyz0123456789"\n'
        "def helper():\n"
        "    return KEY\n"
    )
    info_secret = describe_file_role(
        "backend/src/app/config.py", secret_src, parse_python(secret_src)
    )
    assert "github_pat_" not in info_secret.purpose_summary
    ctx = extract_code_context(secret_src, 2, radius=2)
    assert len(ctx) == 1
    assert ctx[0].text == REDACTED_PLACEHOLDER
    assert ctx[0].highlighted is True


def test_build_impact_explanations_prioritizes_changed_symbols_tests_and_low_noise_imports():
    commit = "a" * 40
    sources = {
        "backend/src/app/auth.py": (
            '"""Core authentication service and error types."""\n'
            "class MailDeliveryError(Exception):\n"
            "    pass\n"
            "class AuthService:\n"
            "    def link_github(self, user_id):\n"
            "        return user_id\n"
        ),
        "backend/src/app/routes/auth_route.py": (
            '"""HTTP routes for login and GitHub OAuth linking."""\n'
            "from app.auth import AuthService\n\n"
            "def link_endpoint(user_id):\n"
            "    svc = AuthService()\n"
            "    return svc.link_github(user_id)\n"
        ),
        "backend/src/app/adapters/account_mail.py": (
            '"""SMTP email delivery adapter."""\n'
            "from app.auth import MailDeliveryError\n\n"
            "def send_mail():\n"
            "    raise MailDeliveryError('failed')\n"
        ),
        "backend/tests/unit/test_github_oauth.py": (
            '"""Tests for GitHub OAuth account linking."""\n'
            "from app.auth import AuthService\n\n"
            "def test_link_github():\n"
            "    assert AuthService().link_github('u1') == 'u1'\n"
        ),
    }
    graph = build_graph("demo-repo", commit, sources, _noop_js)
    summary = impact(graph, {"backend/src/app/auth.py"})
    changes = [
        CommitChange(
            path="backend/src/app/auth.py",
            change="modified",
            changed_symbols=[
                ChangedSymbol(
                    name="AuthService.link_github",
                    kind="method",
                    change="modified",
                    line_start=5,
                    line_end=6,
                )
            ],
            direct_dependents=summary.direct,
            direct_impact_count=len(summary.direct),
        )
    ]

    details, hubs = build_impact_explanations(changes, summary, graph, None, sources, {}, _noop_js)
    assert hubs == []
    by_path = {d.path: d for d in details}

    # 1. API route imports AuthService whose method AuthService.link_github changed -> HIGH
    route = by_path["backend/src/app/routes/auth_route.py"]
    assert route.relation == "direct"
    assert route.impact_strength == "high"
    assert route.is_test is False
    assert route.role_label == "API Endpoint"
    assert "AuthService" in route.imported_symbols
    assert "AuthService" in route.matched_changed_symbols
    assert route.evidence_line == 2
    assert any(line.highlighted and "AuthService" in line.text for line in route.evidence_context)
    assert len(route.evidence_context) >= 4
    assert any(
        u.symbol == "AuthService" and u.enclosing_scope == "link_endpoint"
        for u in route.usage_lines
    )
    assert "API endpoint" in route.suggested_check
    assert "link_endpoint" in route.suggested_check

    # 2. Test file separated via is_test=True and prioritized as high with pytest command hint
    test_file = by_path["backend/tests/unit/test_github_oauth.py"]
    assert test_file.is_test is True
    assert test_file.role_label == "Kiểm thử tự động"
    assert test_file.impact_strength == "high"
    assert "pytest backend/tests/unit/test_github_oauth.py" in test_file.suggested_check

    # 3. Mail adapter only imports unchanged MailDeliveryError -> LOW priority!
    mailer = by_path["backend/src/app/adapters/account_mail.py"]
    assert mailer.impact_strength == "low"
    assert mailer.is_test is False
    assert mailer.imported_symbols == ["MailDeliveryError"]
    assert mailer.matched_changed_symbols == []
    assert "MailDeliveryError" in mailer.reason_text
    assert "không nằm trong phần vừa sửa" in mailer.reason_text.lower()
    assert any(
        u.symbol == "MailDeliveryError" and u.enclosing_scope == "send_mail"
        for u in mailer.usage_lines
    )

    # Ordering: high non-test -> test -> low non-test
    ordered_paths = [d.path for d in details]
    assert ordered_paths.index("backend/src/app/routes/auth_route.py") < ordered_paths.index(
        "backend/tests/unit/test_github_oauth.py"
    )
    assert ordered_paths.index("backend/tests/unit/test_github_oauth.py") < ordered_paths.index(
        "backend/src/app/adapters/account_mail.py"
    )


def test_build_impact_explanations_detects_central_hub_and_multihop_stepper():
    commit = "b" * 40
    sources = {
        "backend/src/app/storage/auth_schema.py": (
            '"""Auth tables definition."""\ndef add_auth_tables():\n    return [\'web_users\']\n'
        ),
        "backend/src/app/storage/schema.py": (
            '"""Central SQLAlchemy metadata aggregator."""\n'
            "from app.storage.auth_schema import add_auth_tables\n"
            "METADATA = add_auth_tables()\n"
        ),
    }
    # 6 downstream stores all depend on central hub `schema.py`
    for idx in range(6):
        sources[f"backend/src/app/storage/store_{idx}.py"] = (
            f'"""Store module {idx}."""\n'
            "from app.storage.schema import METADATA\n\n"
            f"def query_{idx}():\n"
            "    return METADATA\n"
        )
    # Plus a 3-hop leaf depending on store_0
    sources["backend/src/app/services/report_service.py"] = (
        '"""Report orchestration service."""\n'
        "from app.storage.store_0 import query_0\n\n"
        "def run_report():\n"
        "    return query_0()\n"
    )

    graph = build_graph("demo-repo", commit, sources, _noop_js)
    summary = impact(graph, {"backend/src/app/storage/auth_schema.py"})
    changes = [
        CommitChange(
            path="backend/src/app/storage/auth_schema.py",
            change="modified",
            changed_symbols=[
                ChangedSymbol(
                    name="add_auth_tables",
                    kind="function",
                    change="modified",
                    line_start=2,
                    line_end=3,
                )
            ],
            direct_dependents=summary.direct,
            indirect_dependents=summary.indirect,
            direct_impact_count=len(summary.direct),
            indirect_impact_count=len(summary.indirect),
        )
    ]

    details, hubs = build_impact_explanations(changes, summary, graph, None, sources, {}, _noop_js)
    assert len(hubs) == 1
    assert hubs[0].path == "backend/src/app/storage/schema.py"
    assert hubs[0].dependent_count == 7  # 6 stores + 1 report_service

    by_path = {d.path: d for d in details}
    report_svc = by_path["backend/src/app/services/report_service.py"]
    assert report_svc.relation == "indirect"
    assert report_svc.distance == 3
    assert report_svc.via_hub == "backend/src/app/storage/schema.py"
    assert len(report_svc.hop_steps) == 3
    assert report_svc.hop_steps[0].from_path == "backend/src/app/storage/auth_schema.py"
    assert report_svc.hop_steps[0].to_path == "backend/src/app/storage/schema.py"
    assert report_svc.hop_steps[0].is_hub is True
    assert "add_auth_tables" in report_svc.hop_steps[0].imported_symbols
    assert report_svc.hop_steps[2].to_path == "backend/src/app/services/report_service.py"
    assert "query_0" in report_svc.hop_steps[2].imported_symbols
    assert any(
        u.symbol == "query_0" and u.enclosing_scope == "run_report" for u in report_svc.usage_lines
    )


def test_indirect_step1_unchanged_symbol_drops_noise_to_low():
    commit = "c" * 40
    sources = {
        "backend/src/app/auth.py": (
            "class AuthFailure(Exception):\n"
            "    pass\n"
            "class AuthService:\n"
            "    def verify_github(self):\n"
            "        return True\n"
        ),
        "backend/src/app/storage/project_store.py": (
            "from app.auth import AuthFailure\n"
            "class PostgresProjectStore:\n"
            "    def get(self):\n"
            "        raise AuthFailure('missing')\n"
        ),
        "scripts/auth/backup_local.py": (
            "from app.storage.project_store import PostgresProjectStore\n"
            "def run_backup():\n"
            "    return PostgresProjectStore()\n"
        ),
    }
    graph = build_graph("demo-repo", commit, sources, _noop_js)
    summary = impact(graph, {"backend/src/app/auth.py"})
    changes = [
        CommitChange(
            path="backend/src/app/auth.py",
            change="modified",
            changed_symbols=[
                ChangedSymbol(
                    name="AuthService.verify_github",
                    kind="method",
                    change="modified",
                    line_start=4,
                    line_end=5,
                )
            ],
            direct_dependents=summary.direct,
            indirect_dependents=summary.indirect,
            direct_impact_count=len(summary.direct),
            indirect_impact_count=len(summary.indirect),
        )
    ]
    details, _ = build_impact_explanations(changes, summary, graph, None, sources, {}, _noop_js)
    backup = {d.path: d for d in details}["scripts/auth/backup_local.py"]
    assert backup.relation == "indirect"
    assert backup.impact_strength == "low"
    assert "đứt mạch ngay Bước 1" in backup.reason_text
    assert "KHÔNG nằm trong phần vừa sửa" in backup.hop_steps[0].explanation

    facts, relevant_pairs = build_impact_edge_facts(
        changes, summary, graph, None, sources, {}, _noop_js
    )
    assert ("backend/src/app/storage/project_store.py", "backend/src/app/auth.py") in relevant_pairs
    assert any(
        f.source_path == "backend/src/app/auth.py"
        and f.target_path == "backend/src/app/storage/project_store.py"
        and "AuthFailure" in f.imported_symbols
        and "from app.auth import AuthFailure" in f.snippet
        for f in facts
    )


def test_validate_impact_ai_explanation_filters_hallucinated_paths_and_unsafe_text():
    allowed = {"backend/src/app/auth.py", "backend/src/app/mail.py"}
    valid = validate_impact_ai_explanation(
        {
            "role_summary": "Adapter gửi email xác thực tài khoản qua SMTP.",
            "why_impacted": "File này chỉ import MailDeliveryError không bị chỉnh sửa.",
            "risk_assessment": "low",
            "risk_reason": "Không chạm trực tiếp vào phương thức AuthService.link_github vừa đổi.",
            "what_to_test": ["Chạy test gửi mail cơ bản nếu muốn xác nhận import ổn định."],
            "limitations": ["Phân tích dựa trên mã nguồn tĩnh, chưa chạy test thực tế."],
            "evidence_paths": [
                "backend/src/app/mail.py",
                "backend/src/app/invented.py",
                "backend/src/app/auth.py",
            ],
        },
        allowed,
    )
    assert valid["risk_assessment"] == "low"
    assert valid["evidence_paths"] == ["backend/src/app/mail.py", "backend/src/app/auth.py"]

    # Rejects HTML injection or invalid risk_assessment
    with pytest.raises(ValueError, match="provider_invalid_output"):
        validate_impact_ai_explanation(
            {
                "role_summary": "<script>alert(1)</script> mail adapter",
                "why_impacted": "Import MailDeliveryError",
                "risk_assessment": "low",
                "risk_reason": "Không chạm symbol đổi.",
                "what_to_test": ["Test mail"],
                "limitations": [],
                "evidence_paths": [],
            },
            allowed,
        )

    with pytest.raises(ValueError, match="provider_invalid_output"):
        validate_impact_ai_explanation(
            {
                "role_summary": "Adapter gửi mail",
                "why_impacted": "Import MailDeliveryError",
                "risk_assessment": "critical",
                "risk_reason": "Không hợp lệ.",
                "what_to_test": ["Test mail"],
                "limitations": [],
                "evidence_paths": [],
            },
            allowed,
        )
