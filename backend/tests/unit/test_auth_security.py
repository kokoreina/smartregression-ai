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
        email=" Huy@Example.com ", password=" A long Password 1! ", display_name=" Huy "
    )
    assert str(value.email) == "huy@example.com"
    assert value.password.get_secret_value() == " A long Password 1! "
    assert value.display_name == "Huy"
    assert "A long Password 1!" not in repr(value)


@pytest.mark.parametrize(
    "password",
    [
        "Ab1!xyz",  # only 7 chars
        "alllowercase1!",  # missing uppercase
        "ALLUPPERCASE1!",  # missing lowercase
        "NoDigitsHere!",  # missing digit
        "NoSpecial123",  # missing special char
        "Aa1!" + "x" * 126,  # > 128 chars
    ],
)
def test_password_length_is_enforced(password):
    with pytest.raises(ValidationError):
        Registration(email="huy@example.com", password=password, display_name="Huy")


def test_password_accepts_minimum_8_chars_with_all_four_classes():
    value = Registration(email="huy@example.com", password="Abcdef1!", display_name="Huy")
    assert value.password.get_secret_value() == "Abcdef1!"


def test_verify_registrable_email_blocks_disposable_typo_and_missing_mx():
    from types import SimpleNamespace

    import dns.resolver

    from smartregression.adapters.email_deliverability import verify_registrable_email
    from smartregression.application.auth import AuthFailure

    for bad in ("fake@mailinator.com", "tmp@yopmail.com", "demo@example.com"):
        with pytest.raises(AuthFailure) as exc:
            verify_registrable_email(bad)
        assert exc.value.code == "disposable_email_not_allowed"
        assert exc.value.status == 422

    with pytest.raises(AuthFailure) as typo_exc:
        verify_registrable_email("an@gamil.com")
    assert typo_exc.value.code == "invalid_email_domain"

    class FakeNxResolver:
        def resolve(self, domain, rdtype):
            raise dns.resolver.NXDOMAIN()

    with pytest.raises(AuthFailure) as nx_exc:
        verify_registrable_email("user@nonexistent-domain-xyz.vn", resolver=FakeNxResolver())
    assert nx_exc.value.code == "invalid_email_domain"

    class FakeNullMxResolver:
        def resolve(self, domain, rdtype):
            return [SimpleNamespace(exchange=".")]

    with pytest.raises(AuthFailure) as null_exc:
        verify_registrable_email("user@no-mail-domain.vn", resolver=FakeNullMxResolver())
    assert null_exc.value.code == "invalid_email_domain"

    class FakeValidMxResolver:
        def resolve(self, domain, rdtype):
            assert rdtype == "MX"
            return [SimpleNamespace(exchange="aspmx.l.google.com.")]

    verify_registrable_email("realuser@gmail.com", resolver=FakeValidMxResolver())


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
            "password": "Very-Secure-Password-123!",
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
            "password": "Very-Secure-Password-999!",
            "display_name": "Probe",
        },
        headers={"Origin": origin, "X-CSRF-Token": csrf_atk},
    )
    assert probe.status_code == 202
    assert attacker.get("/api/v1/auth/verification-status").json() == {"verified": False}


def test_register_api_rejects_weak_password_and_fake_email_before_creating_user():
    from types import SimpleNamespace

    import dns.resolver

    from smartregression.adapters.email_deliverability import verify_registrable_email

    users: dict[str, User] = {}
    sent: list[tuple[str, str, str]] = []

    class _Tx:
        def take_limit(self, *_a):
            return True

        def user_by_email(self, email):
            return next((u for u in users.values() if u.email == email), None)

        def insert_user(self, user):
            users[user.id] = user
            return True

        def create_token(self, *_a):
            pass

    class _Store:
        @contextmanager
        def transaction(self):
            yield _Tx()

    class _Hasher:
        def hash(self, v):
            return f"h:{v}"

        def verify(self, pw, digest):
            return f"h:{pw}" == digest

    class _Mailer:
        def send(self, email, purpose, token):
            sent.append((email, purpose, token))

    class _Resolver:
        def resolve(self, domain, rdtype):
            if domain == "gmail.com" and rdtype == "MX":
                return [SimpleNamespace(exchange="aspmx.l.google.com.")]
            raise dns.resolver.NXDOMAIN()

    auth_service = AuthService(
        _Store(),
        _Hasher(),
        _Mailer(),
        digest=lambda v: f"d:{v}",
        email_verifier=lambda email: verify_registrable_email(email, resolver=_Resolver()),
    )
    origin = "http://127.0.0.1:5173"
    settings = AuthSettings(origin, b"x" * 32, local_http=True)
    app = create_app(auth_service=auth_service, auth_settings=settings, mode="product")
    client = TestClient(app, base_url=origin)
    csrf = client.get("/api/v1/auth/csrf").json()["token"]
    headers = {"Origin": origin, "X-CSRF-Token": csrf}

    for weak_pw in ("Ab1!xyz", "abcdef1!", "ABCDEF1!", "Abcdefg!", "Abcdef12"):
        resp = client.post(
            "/api/v1/auth/register",
            json={"email": "an@gmail.com", "password": weak_pw, "display_name": "Ha An"},
            headers=headers,
        )
        assert resp.status_code == 422
        assert resp.json()["code"] == "weak_password"

    disposable = client.post(
        "/api/v1/auth/register",
        json={"email": "fake@mailinator.com", "password": "Abcdef1!", "display_name": "Ha An"},
        headers=headers,
    )
    assert disposable.status_code == 422
    assert disposable.json()["code"] == "disposable_email_not_allowed"

    typo = client.post(
        "/api/v1/auth/register",
        json={"email": "an@gamil.com", "password": "Abcdef1!", "display_name": "Ha An"},
        headers=headers,
    )
    assert typo.status_code == 422
    assert typo.json()["code"] == "invalid_email_domain"

    nx = client.post(
        "/api/v1/auth/register",
        json={
            "email": "an@no-such-domain-12345.vn",
            "password": "Abcdef1!",
            "display_name": "Ha An",
        },
        headers=headers,
    )
    assert nx.status_code == 422
    assert nx.json()["code"] == "invalid_email_domain"

    assert len(users) == 0
    assert len(sent) == 0

    ok = client.post(
        "/api/v1/auth/register",
        json={"email": "an@gmail.com", "password": "Abcdef1!", "display_name": "Ha An"},
        headers=headers,
    )
    assert ok.status_code == 202
    assert len(users) == 1
    assert len(sent) == 1
    assert sent[0][0] == "an@gmail.com"
