"""Bounded public GitHub failure codes; never expose upstream messages or credentials."""

import json
import math
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime


class RepositoryRateLimit(ValueError):
    def __init__(self, header=None, *, reset=None):
        super().__init__("github_rate_limit")
        now = datetime.now(UTC)
        try:
            seconds = math.ceil(float(header))
        except ValueError, TypeError, OverflowError:
            try:
                seconds = math.ceil((parsedate_to_datetime(header) - now).total_seconds())
            except ValueError, TypeError, OverflowError:
                seconds = 60
        try:
            seconds = max(seconds, math.ceil(float(reset) - now.timestamp()))
        except ValueError, TypeError, OverflowError:
            pass
        self.retry_after = max(1, min(seconds, 86400))


def response_error(status, headers, body=b""):
    if status in {200, 304}:
        return None
    message = ""
    try:
        message = str(json.loads(body[:65536]).get("message", "")).lower()
    except ValueError, AttributeError, UnicodeError:
        pass
    if status == 429 or (
        status == 403
        and (
            headers.get("x-ratelimit-remaining") == "0"
            or headers.get("retry-after")
            or "rate limit" in message
            or "abuse detection" in message
        )
    ):
        return RepositoryRateLimit(
            headers.get("retry-after"),
            reset=headers.get("x-ratelimit-reset")
            if headers.get("x-ratelimit-remaining") == "0"
            else None,
        )
    if status == 409 and "repository is empty" in message:
        return ValueError("github_repository_empty")
    return ValueError(
        "github_authentication_failed"
        if status == 401
        else "github_forbidden"
        if status == 403
        else "github_repository_or_commit_not_found"
        if status == 404
        else "github_redirect_rejected"
        if 300 <= status < 400
        else "github_unavailable"
    )
