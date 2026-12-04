"""Unit tests for collaboration logic: GitHub parsing, attribution, watch paths & AI digest."""

from __future__ import annotations

import pytest

from smartregression.core.collaboration import (
    attribute_commit,
    match_watch_paths,
    parse_github_profile_input,
    safe_github_avatar_url,
    summarize_commit_batch,
    validate_commit_ai_summary,
    validate_watch_paths,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("KaiTrann", "KaiTrann"),
        ("@KaiTrann", "KaiTrann"),
        ("  https://github.com/KaiTrann  ", "KaiTrann"),
        ("https://www.github.com/KaiTrann/", "KaiTrann"),
        ("github.com/kai-trann-99", "kai-trann-99"),
        ("http://github.com/a", "a"),
    ],
)
def test_parse_github_profile_input_valid(raw, expected):
    assert parse_github_profile_input(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "https://github.com/KaiTrann/repo",
        "https://github.com.evil/KaiTrann",
        "https://gitlab.com/KaiTrann",
        "-badstart",
        "badend-",
        "double--hyphen",
        "https://github.com/KaiTrann?tab=repos",
        "javascript:alert(1)",
        "a" * 40,
    ],
)
def test_parse_github_profile_input_rejects_invalid(raw):
    with pytest.raises(ValueError, match="invalid_github_username"):
        parse_github_profile_input(raw)


def test_safe_github_avatar_url():
    valid = "https://avatars.githubusercontent.com/u/123456?v=4"
    assert safe_github_avatar_url(valid) == valid
    assert safe_github_avatar_url("http://avatars.githubusercontent.com/u/1") is None
    assert safe_github_avatar_url("https://evil.example/avatar.png") is None
    assert safe_github_avatar_url(None) is None


def test_validate_watch_paths():
    assert validate_watch_paths([" ./frontend/src/ ", "backend\\api\\", "frontend/src"]) == [
        "frontend/src",
        "backend/api",
    ]
    with pytest.raises(ValueError, match="invalid_watch_path"):
        validate_watch_paths(["../secrets"])
    with pytest.raises(ValueError, match="invalid_watch_path"):
        validate_watch_paths(["/etc/passwd"])
    with pytest.raises(ValueError, match="too_many_watch_paths"):
        validate_watch_paths([f"dir{i}" for i in range(21)])


def test_attribute_commit_priority_order():
    participants = [
        {
            "user_id": "11111111-1111-4111-8111-111111111111",
            "display_name": "Hùng Khánh",
            "role": "owner",
            "github_login": "KaiTrann",
            "github_user_id": 1001,
            "github_avatar_url": "https://avatars.githubusercontent.com/u/1001?v=4",
            "github_login_override": None,
            "github_user_id_override": None,
        },
        {
            "user_id": "22222222-2222-4222-8222-222222222222",
            "display_name": "Minh Dev",
            "role": "member",
            "github_login": "oldhandle",
            "github_user_id": 2002,
            "github_avatar_url": None,
            "github_login_override": "MinhOverride",
            "github_user_id_override": 3003,
        },
    ]

    # 1. Owner override by numeric ID wins
    res_override_id = attribute_commit(
        {"author_github_id": 3003, "author_login": "anything", "author_name": "Git Name"},
        participants,
    )
    assert res_override_id["display_name"] == "Minh Dev"
    assert res_override_id["attribution"] == "owner_mapped"
    assert res_override_id["role"] == "member"

    # 2. Profile link by numeric ID wins even if user renamed login on GitHub
    res_profile_id = attribute_commit(
        {"author_github_id": 1001, "author_login": "RenamedHandle", "author_name": "Khanh"},
        participants,
    )
    assert res_profile_id["display_name"] == "Hùng Khánh"
    assert res_profile_id["attribution"] == "profile_link"
    assert res_profile_id["role"] == "owner"

    # 3. Owner override by login (case-insensitive)
    res_override_login = attribute_commit(
        {"author_github_id": None, "author_login": "minhoverride"},
        participants,
    )
    assert res_override_login["display_name"] == "Minh Dev"
    assert res_override_login["attribution"] == "owner_mapped"

    # 4. Profile link by login (case-insensitive)
    res_profile_login = attribute_commit(
        {"author_github_id": None, "author_login": "kaitrann"},
        participants,
    )
    assert res_profile_login["display_name"] == "Hùng Khánh"
    assert res_profile_login["attribution"] == "profile_link"

    # 5. Unlinked contributor falls back cleanly to GitHub metadata
    res_unlinked = attribute_commit(
        {
            "author_github_id": 9999,
            "author_login": "stranger",
            "author_name": "External Contributor",
            "author_avatar_url": "https://avatars.githubusercontent.com/u/9999?v=4",
        },
        participants,
    )
    assert res_unlinked["user_id"] is None
    assert res_unlinked["display_name"] == "External Contributor"
    assert res_unlinked["github_login"] == "stranger"
    assert res_unlinked["attribution"] == "github_unlinked"


def test_summarize_commit_batch_and_match_watch_paths():
    changes = [
        {
            "path": "backend/src/auth/login.py",
            "change": "modified",
            "added_lines": 18,
            "removed_lines": 5,
            "changed_symbols": [{"name": "verify_token", "kind": "function", "change": "modified"}],
        },
        {
            "path": "frontend/src/App.tsx",
            "change": "added",
            "added_lines": 40,
            "removed_lines": 0,
            "changed_symbols": [],
        },
    ]
    summary, digest = summarize_commit_batch(
        changes=changes,
        direct_paths=["backend/src/api/routes.py"],
        indirect_paths=["frontend/src/features/dashboard.tsx"],
        source_roots=["backend/src"],
        unresolved_clue_count=1,
        coverage_status="complete",
        limitations=["Static impact only."],
    )
    assert len(digest) == 64
    assert summary["changed_file_count"] == 2
    assert summary["total_added_lines"] == 58
    assert summary["total_removed_lines"] == 5
    assert summary["direct_impact_count"] == 1
    assert summary["indirect_impact_count"] == 1
    assert any(s["name"] == "verify_token" for s in summary["top_symbols"])
    assert any(a["area"] == "backend/src" and a["file_count"] == 1 for a in summary["areas"])

    # Direct change match (no prefix false positive)
    touched, paths, reason = match_watch_paths(
        summary["changed_paths"],
        summary["direct_impact_paths"],
        summary["indirect_impact_paths"],
        ["backend/src/auth", "frontend/src2"],
    )
    assert touched is True
    assert paths == ["backend/src/auth"]
    assert reason == "direct_change"

    # Impact propagation match
    touched2, paths2, reason2 = match_watch_paths(
        summary["changed_paths"],
        summary["direct_impact_paths"],
        summary["indirect_impact_paths"],
        ["backend/src/api"],
    )
    assert touched2 is True
    assert paths2 == ["backend/src/api"]
    assert reason2 == "impact_propagation"

    # Unrelated watch path
    touched3, paths3, reason3 = match_watch_paths(
        summary["changed_paths"],
        summary["direct_impact_paths"],
        summary["indirect_impact_paths"],
        ["docs"],
    )
    assert touched3 is False and paths3 == [] and reason3 is None


def test_validate_commit_ai_summary_filters_hallucinations_and_blocks_unsafe():
    allowed = {"backend/src/auth/login.py", "backend/src/api/routes.py"}
    cleaned = validate_commit_ai_summary(
        {
            "headline": "Cập nhật hàm xác thực token đăng nhập",
            "what_changed": ["Điều chỉnh verify_token trong login.py"],
            "attention_areas": ["Luồng route gọi verify_token"],
            "suggested_checks": ["Chạy test đăng nhập và làm mới phiên"],
            "limitations": ["Chỉ dựa trên phân tích ảnh hưởng tĩnh."],
            "evidence_paths": ["backend/src/auth/login.py", "hallucinated/file.py"],
        },
        allowed,
    )
    assert cleaned["evidence_paths"] == ["backend/src/auth/login.py"]

    with pytest.raises(ValueError, match="provider_invalid_output"):
        validate_commit_ai_summary(
            {
                "headline": "Xem tại https://evil.example/phish",
                "what_changed": ["<script>alert(1)</script>"],
            },
            allowed,
        )
