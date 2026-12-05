"""Google OAuth 2.0 / OIDC authorization code exchange for direct sign-in.

Secrets and access tokens are never logged or returned to callers outside this module.
"""

from __future__ import annotations

import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

GOOGLE_AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"


class GoogleOAuthError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def build_google_authorize_url(client_id: str, redirect_uri: str, state: str) -> str:
    query = urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
        }
    )
    return f"{GOOGLE_AUTHORIZE_URL}?{query}"


def _clean_display_name(raw: str | None, email: str) -> str:
    candidate = (raw or "").strip()
    candidate = "".join(ch for ch in candidate if ord(ch) >= 32 and ord(ch) != 127).strip()
    if not candidate:
        candidate = email.split("@", 1)[0]
    return candidate[:80] or "User"


def exchange_google_code(
    client_id: str,
    client_secret: bytes,
    code: str,
    redirect_uri: str,
    *,
    timeout: float = 10.0,
) -> tuple[str, str]:
    """Exchange Google authorization code for a verified (email, display_name) tuple."""
    body = urlencode(
        {
            "client_id": client_id,
            "client_secret": client_secret.decode("utf-8"),
            "code": code,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
    ).encode("utf-8")
    token_req = Request(
        GOOGLE_TOKEN_URL,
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
        raise GoogleOAuthError("google_oauth_exchange_failed") from None

    access_token = token_data.get("access_token")
    if not isinstance(access_token, str) or not access_token.strip():
        raise GoogleOAuthError("google_oauth_exchange_failed")

    info_req = Request(
        GOOGLE_USERINFO_URL,
        headers={
            "Accept": "application/json",
            "Authorization": f"Bearer {access_token}",
            "User-Agent": "SmartRegression-AI",
        },
        method="GET",
    )
    try:
        with urlopen(info_req, timeout=timeout) as resp:
            info = json.loads(resp.read(65_536).decode("utf-8"))
    except HTTPError, URLError, TimeoutError, ValueError, OSError:
        raise GoogleOAuthError("google_oauth_exchange_failed") from None

    raw_email = info.get("email")
    email_verified = info.get("email_verified")
    if not isinstance(raw_email, str) or "@" not in raw_email or email_verified is not True:
        raise GoogleOAuthError("google_email_unverified")

    email = raw_email.strip().lower()
    name = _clean_display_name(
        info.get("name") if isinstance(info.get("name"), str) else None, email
    )
    return email, name
