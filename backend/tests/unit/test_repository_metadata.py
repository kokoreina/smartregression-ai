"""Conditional metadata reads are bounded and never acquire source or invoke AI."""

from pathlib import Path

import httpx
import pytest

from smartregression.adapters.github_errors import RepositoryRateLimit, response_error
from smartregression.adapters.github_repository import GithubRepository

SHA = "a" * 40


def source(handler, **kwargs):
    return GithubRepository(
        "https://github.com/owner/repo",
        Path("unused"),
        httpx.Client(transport=httpx.MockTransport(handler)),
        **kwargs,
    )


def test_conditional_metadata_uses_explicit_default_branch_and_reuses_304():
    seen = []
    pr_head = "c" * 40
    pr_base = "a" * 40

    def handler(req):
        seen.append(req)
        if req.headers.get("if-none-match"):
            return httpx.Response(304)
        if req.url.path.endswith("/commits"):
            assert req.url.params["sha"] == "release/v2"
            assert req.url.params["per_page"] == "10"
            return httpx.Response(
                200,
                headers={"ETag": '"commits"'},
                json=[
                    {
                        "sha": SHA,
                        "commit": {"message": "Update", "author": {"date": "2026-12-01"}},
                        "parents": [{"sha": "b" * 40}],
                    }
                ],
            )
        if req.url.path.endswith("/pulls"):
            assert req.url.params["state"] == "open"
            return httpx.Response(
                200,
                headers={"ETag": '"pulls"'},
                json=[
                    {
                        "number": 79,
                        "title": "feat: preview open PR impact",
                        "head": {"sha": pr_head, "ref": "feat/pr-impact"},
                        "base": {"sha": pr_base, "ref": "release/v2"},
                        "updated_at": "2026-12-05T03:00:00Z",
                        "draft": False,
                        "user": {
                            "login": "KaiTrann",
                            "avatar_url": "https://avatars.githubusercontent.com/u/1?v=4",
                        },
                    },
                    # Same-SHA PR should be skipped cleanly
                    {
                        "number": 80,
                        "title": "empty PR",
                        "head": {"sha": pr_base, "ref": "empty"},
                        "base": {"sha": pr_base, "ref": "release/v2"},
                    },
                ],
            )
        return httpx.Response(
            200,
            headers={"ETag": '"repo"'},
            json={
                "private": False,
                "full_name": "owner/repo",
                "default_branch": "release/v2",
            },
        )

    first = source(handler, token="synthetic-token").metadata()
    second = source(handler, token="synthetic-token").metadata(first)
    assert first == second and len(seen) == 6
    assert all(r.url.host == "api.github.com" for r in seen)
    assert first["overview"]["commits"][0]["parents"] == ["b" * 40]
    prs = first["overview"]["open_pull_requests"]
    assert len(prs) == 1
    assert prs[0]["number"] == 79
    assert prs[0]["head_sha"] == pr_head
    assert prs[0]["base_sha"] == pr_base
    assert prs[0]["head_ref"] == "feat/pr-impact"
    assert prs[0]["base_ref"] == "release/v2"
    assert prs[0]["author_login"] == "KaiTrann"
    assert prs[0]["html_url"] == "https://github.com/owner/repo/pull/79"
    assert "Authorization" not in str(first)


@pytest.mark.parametrize(
    ("status", "headers", "message", "code"),
    [
        (401, {}, b"", "github_authentication_failed"),
        (403, {}, b"", "github_forbidden"),
        (403, {"x-ratelimit-remaining": "0"}, b"", "github_rate_limit"),
        (403, {}, b'{"message":"You have exceeded a secondary rate limit"}', "github_rate_limit"),
        (429, {"retry-after": "72"}, b"", "github_rate_limit"),
        (404, {}, b"", "github_repository_or_commit_not_found"),
        (500, {}, b"", "github_unavailable"),
    ],
)
def test_public_error_classification(status, headers, message, code):
    assert str(response_error(status, headers, message)) == code


def test_primary_limit_uses_reset_without_retry_after():
    import time

    failure = response_error(
        403, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(int(time.time()) + 1800)}
    )
    assert isinstance(failure, RepositoryRateLimit) and failure.retry_after >= 1799


def test_default_branch_change_does_not_reuse_commit_validator():
    def handler(req):
        if req.url.path.endswith("/commits"):
            assert "if-none-match" not in req.headers
            assert req.url.params["sha"] == "new-main"
            return httpx.Response(200, json=[])
        return httpx.Response(
            200, json={"private": False, "full_name": "owner/repo", "default_branch": "new-main"}
        )

    value = source(handler).metadata(
        {"repository": {"default_branch": "old"}, "commits_etag": '"old"', "commits": []}
    )
    assert value["overview"]["default_branch"] == "new-main"


def test_preflight_failure_does_not_touch_the_network():
    class Gate:
        def reserve(self, **_):
            raise RepositoryRateLimit(120)

    with pytest.raises(RepositoryRateLimit):
        source(lambda _: pytest.fail("Network must not run"), gate=Gate()).inspect()


@pytest.mark.parametrize("value", ["inf", "-inf", "nan", "not-a-number", None])
def test_malformed_rate_headers_have_a_bounded_fallback(value):
    failure = RepositoryRateLimit(value, reset=value)
    assert 1 <= failure.retry_after <= 86400


def test_metadata_caps_the_acquisition_deadline():
    import time

    reader = source(lambda _: httpx.Response(500))
    started = time.monotonic()
    with pytest.raises(ValueError, match="github_unavailable"):
        reader.metadata()
    assert reader.deadline <= started + 60.1
