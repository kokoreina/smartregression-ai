"""GitHub OAuth code exchange and signed state verification for account linking.

Secrets and access tokens are never logged or returned to callers outside this module.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from smartregression.core.collaboration import parse_github_profile_input

AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
TOKEN_URL = "https://github.com/login/oauth/access_token"
USER_URL = "https://api.github.com/user"
STATE_TTL_SECONDS = 600
AVATAR_PREFIX = "https://avatars.githubusercontent.com/"


class GithubOAuthError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _sign_state(secret: bytes, state: str, user_id: str, session_digest: str, exp: int) -> str:
    payload = f"{state}:{user_id}:{session_digest}:{exp}".encode()
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()


def issue_oauth_state(
    secret: bytes, user_id: str, session_digest: str, now: int | None = None
) -> tuple[str, str]:
    """Return (state_param, signed_cookie_value) bound to the current user session."""
    current = int(time.time()) if now is None else now
    exp = current + STATE_TTL_SECONDS
    state = secrets.token_urlsafe(32)
    sig = _sign_state(secret, state, user_id, session_digest, exp)
    return state, f"{state}.{exp}.{sig}"


def verify_oauth_state(
    secret: bytes,
    state_param: str,
    cookie_value: str,
    user_id: str,
    session_digest: str,
    now: int | None = None,
) -> bool:
    if not state_param or not cookie_value or not user_id or not session_digest:
        return False
    parts = cookie_value.split(".")
    if len(parts) != 3:
        return False
    stored_state, raw_exp, stored_sig = parts
    try:
        exp = int(raw_exp)
    except ValueError:
        return False
    current = int(time.time()) if now is None else now
    if exp < current:
        return False
    if not hmac.compare_digest(stored_state, state_param):
        return False
    expected_sig = _sign_state(secret, stored_state, user_id, session_digest, exp)
    return hmac.compare_digest(stored_sig, expected_sig)


def build_authorize_url(client_id: str, redirect_uri: str, state: str) -> str:
    query = urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": "read:user",
            "state": state,
        }
    )
    return f"{AUTHORIZE_URL}?{query}"


def exchange_code_for_profile(
    client_id: str,
    client_secret: bytes,
    code: str,
    redirect_uri: str,
    *,
    timeout: float = 10.0,
) -> tuple[str, int, str | None]:
    """Exchange OAuth code for a verified (login, user_id, avatar_url) tuple."""
    body = urlencode(
        {
            "client_id": client_id,
            "client_secret": client_secret.decode("utf-8"),
            "code": code,
            "redirect_uri": redirect_uri,
        }
    ).encode("utf-8")
    token_req = Request(
        TOKEN_URL,
        data=body,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "SmartRegression-AI",
        },
        method="POST",
    )
    try:
        with urlopen(token_req, timeout=timeout) as resp:
            token_data = json.loads(resp.read(32_768).decode("utf-8"))
    except HTTPError, URLError, TimeoutError, ValueError, OSError:
        raise GithubOAuthError("github_oauth_exchange_failed") from None

    access_token = token_data.get("access_token")
    if not isinstance(access_token, str) or not access_token.strip():
        raise GithubOAuthError("github_oauth_exchange_failed")

    user_req = Request(
        USER_URL,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {access_token}",
            "User-Agent": "SmartRegression-AI",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        method="GET",
    )
    try:
        with urlopen(user_req, timeout=timeout) as resp:
            user_data = json.loads(resp.read(65_536).decode("utf-8"))
    except HTTPError, URLError, TimeoutError, ValueError, OSError:
        raise GithubOAuthError("github_oauth_exchange_failed") from None

    raw_login = user_data.get("login")
    raw_id = user_data.get("id")
    raw_avatar = user_data.get("avatar_url")
    if not isinstance(raw_login, str) or not isinstance(raw_id, int) or raw_id <= 0:
        raise GithubOAuthError("github_oauth_exchange_failed")
    try:
        login = parse_github_profile_input(raw_login)
    except ValueError:
        raise GithubOAuthError("github_oauth_exchange_failed") from None

    avatar: str | None = None
    if (
        isinstance(raw_avatar, str)
        and len(raw_avatar) <= 300
        and raw_avatar.startswith(AVATAR_PREFIX)
    ):
        avatar = raw_avatar
    return login, raw_id, avatar
