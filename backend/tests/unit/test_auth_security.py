"""Auth contracts and transport guards, independent of PostgreSQL and SMTP."""

from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from smartregression.adapters.auth_security import (
    CsrfSigner,
    PasswordHasher,
    PendingVerifySigner,
)
from smartregression.api.main import create_app
from smartregression.application.auth import AuthFailure, AuthService, User
from smartregression.auth_config import AuthSettings
from smartregression.contracts.auth import Registration


def test_registration_normalizes_email_without_trimming_password():
    value = Registration(
        email=" Huy@Example.com ", password=" a long password ", display_name=" Huy "
    )
    assert str(value.email) == "huy@example.com"
    assert value.password.get_secret_value() == " a long password "
    assert value.display_name == "Huy"
    assert "a long password" not in repr(value)


@pytest.mark.parametrize("password", ["short", "x" * 129])
def test_password_length_is_enforced(password):
    with pytest.raises(ValidationError):
        Registration(email="huy@example.com", password=password, display_name="Huy")


def test_password_hash_is_salted_and_bad_hash_does_not_escape():
    hasher = PasswordHasher()
    first = hasher.hash("long enough password")
    assert first.startswith("$argon2id$")
    assert first != hasher.hash("long enough password")
    assert hasher.verify("long enough password", first)
    assert not hasher.verify("wrong password", first)
    assert not hasher.verify("wrong password", "corrupt")


def test_csrf_is_signed_expiring_and_bound_to_session():
    signer = CsrfSigner(b"x" * 32)
    token = signer.issue("session-a", now=100)
    assert signer.valid(token, token, "session-a", now=101)
    assert not signer.valid(token, token, "session-b", now=101)
    assert not signer.valid(token, token, "session-a", now=3701)
    assert not signer.valid(token, token, "session-a", now=99)
    assert not signer.valid(token, token + "x", "session-a", now=101)
    assert not signer.valid(token + "x", token + "x", "session-a", now=101)
    assert not signer.valid("é", "é", "session-a", now=101)


def test_api_security_headers_sec_fetch_and_delete_body_limits():
    app = create_app(mode="product")
    client = TestClient(app, base_url="http://127.0.0.1:5173")

    cap = client.get("/api/v1/capabilities")
    assert cap.status_code == 200
    assert cap.headers["x-frame-options"] == "DENY"
    assert cap.headers["x-content-type-options"] == "nosniff"
    assert cap.headers["referrer-policy"] == "no-referrer"
    assert cap.headers["cross-origin-opener-policy"] == "same-origin"
    assert cap.headers["cross-origin-resource-policy"] == "same-origin"
    assert cap.headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in cap.headers["content-security-policy"]

    direct_nav = client.get(
        "/api/v1/capabilities",
        headers={"Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"},
    )
    assert direct_nav.status_code == 403
    assert direct_nav.json()["code"] == "direct_api_navigation_blocked"

    framed = client.get(
        "/api/v1/capabilities",
        headers={"Sec-Fetch-Dest": "iframe"},
    )
    assert framed.status_code == 403

    cross_site = client.get(
        "/api/v1/auth/me",
        headers={"Sec-Fetch-Site": "cross-site"},
    )
    assert cross_site.status_code == 403
    assert cross_site.json()["code"] == "invalid_origin"

    # OAuth callback stays reachable on cross-site top-level redirect (503 unconfigured, not 403)
    oauth_cb = client.get(
        "/api/v1/auth/github/oauth/callback",
        headers={"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate"},
    )
    assert oauth_cb.status_code == 503

    oversized_delete = client.request(
        "DELETE",
        "/api/v1/auth/github",
        content=b"x" * 8193,
        headers={"Content-Type": "application/json"},
    )
    assert oversized_delete.status_code == 413


def test_session_cookie_is_session_only_and_duplicate_github_link_rejected():
    u1 = User("u-1", "a@example.com", "User A", "pw-hash", verified=True, enabled=True)
    u2 = User(
        "u-2",
        "b@example.com",
        "User B",
        "pw-hash",
        verified=True,
        enabled=True,
        github_login="octo",
        github_user_id=777,
        github_verified=True,
    )

    class _Tx:
        def take_limit(self, *_a):
            return True

        def user_by_email(self, email):
            return u1 if email == u1.email else None

        def user_by_id(self, uid):
            return u1 if uid == u1.id else (u2 if uid == u2.id else None)

        def user_by_github_id(self, gid):
            return u2 if gid == u2.github_user_id else None

        def session_user(self, *_a):
            return u1

        def create_session(self, *_a):
            pass

        def revoke_session(self, *_a):
            pass

        def set_github_profile(self, *_a):
            pass

    class _Store:
        @contextmanager
        def transaction(self):
            yield _Tx()

    class _Hasher:
        def hash(self, v):
            return v

        def verify(self, pw, digest):
            return pw == digest

    class _Mailer:
        def send(self, *_a):
            pass

    auth_service = AuthService(_Store(), _Hasher(), _Mailer(), digest=lambda v: f"d:{v}")
    with pytest.raises(AuthFailure, match="github_account_already_linked"):
        auth_service.verify_github_oauth("sess", "octo", 777, None)

    origin = "http://127.0.0.1:5173"
    settings = AuthSettings(origin, b"x" * 32, local_http=True)
    app = create_app(auth_service=auth_service, auth_settings=settings, mode="product")
    client = TestClient(app, base_url=origin)
    csrf_token = client.get("/api/v1/auth/csrf").json()["token"]
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": u1.email, "password": "pw-hash"},
        headers={"Origin": origin, "X-CSRF-Token": csrf_token},
    )
    assert resp.status_code == 200
    session_headers = [
        header for header in resp.headers.get_list("set-cookie") if "sr_dev_session=" in header
    ]
    assert len(session_headers) == 1
    assert "HttpOnly" in session_headers[0]
    assert "SameSite=lax" in session_headers[0]
    assert "Max-Age=" not in session_headers[0]


def test_cross_profile_verification_status_polling_and_anti_enumeration():
    signer = PendingVerifySigner(b"x" * 32)
    signed = signer.issue("11111111-1111-4111-8111-111111111111", now=100)
    assert signer.user_id(signed, now=150) == "11111111-1111-4111-8111-111111111111"
    assert signer.user_id(signed, now=1901) is None
    assert signer.user_id(signed + "x", now=150) is None

    users: dict[str, User] = {}
    tokens: dict[str, tuple[str, str]] = {}
    sent: list[tuple[str, str, str]] = []

    class _Tx:
        def take_limit(self, *_a):
            return True

        def user_by_email(self, email):
            return next((u for u in users.values() if u.email == email), None)

        def user_by_id(self, uid):
            return users.get(uid)

        def insert_user(self, user):
            if any(u.email == user.email for u in users.values()):
                return False
            users[user.id] = user
            return True

        def create_token(self, digest, uid, purpose, _expires):
            tokens[digest] = (uid, purpose)

        def token_user(self, digest, purpose, _now):
            entry = tokens.get(digest)
            return entry[0] if entry and entry[1] == purpose else None

        def consume_token(self, digest, purpose, _now):
            entry = tokens.get(digest)
            if not entry or entry[1] != purpose:
                return False
            del tokens[digest]
            return True

        def set_verified(self, uid):
            u = users[uid]
            users[uid] = User(u.id, u.email, u.display_name, u.password_hash, True, u.enabled)

    class _Store:
        @contextmanager
        def transaction(self):
            yield _Tx()

    class _Hasher:
        def hash(self, v):
            return v

        def verify(self, pw, digest):
            return pw == digest

    class _Mailer:
        def send(self, email, purpose, token):
            sent.append((email, purpose, token))

    auth_service = AuthService(_Store(), _Hasher(), _Mailer(), digest=lambda v: f"d:{v}")
    origin = "http://127.0.0.1:5173"
    settings = AuthSettings(origin, b"x" * 32, local_http=True)
    app = create_app(auth_service=auth_service, auth_settings=settings, mode="product")

    # Profile A registers and waits on /check-email
    profile_a = TestClient(app, base_url=origin)
    csrf_a = profile_a.get("/api/v1/auth/csrf").json()["token"]
    reg = profile_a.post(
        "/api/v1/auth/register",
        json={
            "email": "newuser@example.com",
            "password": "very-secure-password-123",
            "display_name": "New User",
        },
        headers={"Origin": origin, "X-CSRF-Token": csrf_a},
    )
    assert reg.status_code == 202
    assert profile_a.get("/api/v1/auth/verification-status").json() == {"verified": False}

    # Profile B (separate browser profile) opens Gmail and verifies the token
    assert len(sent) == 1
    verify_token = sent[0][2]
    profile_b = TestClient(app, base_url=origin)
    csrf_b = profile_b.get("/api/v1/auth/csrf").json()["token"]
    verified_resp = profile_b.post(
        "/api/v1/auth/verify-email",
        json={"token": verify_token},
        headers={"Origin": origin, "X-CSRF-Token": csrf_b},
    )
    assert verified_resp.status_code == 200

    # Profile A polls verification-status and immediately learns the account is verified
    status_after = profile_a.get("/api/v1/auth/verification-status")
    assert status_after.status_code == 200
    assert status_after.json() == {"verified": True}

    # Anti-enumeration: probing an already-verified email via /register never yields verified=True
    attacker = TestClient(app, base_url=origin)
    csrf_atk = attacker.get("/api/v1/auth/csrf").json()["token"]
    probe = attacker.post(
        "/api/v1/auth/register",
        json={
            "email": "newuser@example.com",
            "password": "very-secure-password-999",
            "display_name": "Probe",
        },
        headers={"Origin": origin, "X-CSRF-Token": csrf_atk},
    )
    assert probe.status_code == 202
    assert attacker.get("/api/v1/auth/verification-status").json() == {"verified": False}
