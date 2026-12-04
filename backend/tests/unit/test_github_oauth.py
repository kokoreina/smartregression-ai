"""Focused unit tests for GitHub OAuth account verification and unlink."""

from contextlib import contextmanager
from urllib.parse import parse_qs, urlsplit

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from smartregression.adapters.auth_security import CsrfSigner
from smartregression.adapters.github_oauth import (
    STATE_TTL_SECONDS,
    issue_oauth_state,
    verify_oauth_state,
)
from smartregression.api.routes.auth import auth_router
from smartregression.application.auth import AuthFailure, AuthService, User
from smartregression.auth_config import AuthSettings


class _FakeTx:
    def __init__(self, user: User):
        self.user = user

    def session_user(self, _digest, _now):
        return self.user

    def user_by_id(self, user_id):
        return self.user if self.user.id == user_id else None

    def set_name(self, _user_id, name):
        self.user = User(
            id=self.user.id,
            email=self.user.email,
            display_name=name,
            password_hash=self.user.password_hash,
            verified=self.user.verified,
            enabled=self.user.enabled,
            github_login=self.user.github_login,
            github_user_id=self.user.github_user_id,
            github_avatar_url=self.user.github_avatar_url,
            github_verified=self.user.github_verified,
        )

    def set_github_profile(self, _user_id, login, gid, avatar, github_verified=False):
        self.user = User(
            id=self.user.id,
            email=self.user.email,
            display_name=self.user.display_name,
            password_hash=self.user.password_hash,
            verified=self.user.verified,
            enabled=self.user.enabled,
            github_login=login,
            github_user_id=gid,
            github_avatar_url=avatar,
            github_verified=bool(github_verified) and login is not None and gid is not None,
        )


class _FakeStore:
    def __init__(self, user: User):
        self.tx = _FakeTx(user)

    @contextmanager
    def transaction(self):
        yield self.tx


class _NoopHasher:
    def hash(self, password):
        return password

    def verify(self, password, digest):
        return password == digest


class _NoopMailer:
    def send(self, email, purpose, token):
        pass


def _build_app(
    *,
    configured: bool = True,
    initial_user: User | None = None,
) -> tuple[FastAPI, _FakeStore, AuthSettings]:
    user = initial_user or User(
        id="u-1",
        email="user@example.com",
        display_name="Tester",
        password_hash="hash",
        verified=True,
        enabled=True,
        github_login="andangbuon2607",
        github_user_id=12345,
        github_avatar_url="https://avatars.githubusercontent.com/u/12345",
        github_verified=False,
    )
    store = _FakeStore(user)
    service = AuthService(
        store,
        _NoopHasher(),
        _NoopMailer(),
        digest=lambda s: f"dig:{s}",
    )
    settings = AuthSettings(
        frontend_origin="http://127.0.0.1:5173",
        csrf_secret=b"x" * 40,
        local_http=True,
        github_oauth_client_id="gh_client_123" if configured else None,
        github_oauth_client_secret=b"gh_secret_456" if configured else None,
    )
    app = FastAPI()

    @app.exception_handler(AuthFailure)
    def _handle_auth_failure(_request, exc: AuthFailure):
        return JSONResponse(status_code=exc.status, content={"code": exc.code, "message": exc.code})

    app.state.auth_settings = settings
    app.state.auth_service = service
    app.include_router(auth_router())
    return app, store, settings


def _csrf_headers(
    settings: AuthSettings, session_cookie: str
) -> tuple[dict[str, str], dict[str, str]]:
    token = CsrfSigner(settings.csrf_secret).issue(session_cookie)
    cookies = {
        settings.session_cookie: session_cookie,
        settings.csrf_cookie: token,
    }
    headers = {
        "Origin": settings.frontend_origin,
        "X-CSRF-Token": token,
    }
    return cookies, headers


def test_oauth_state_sign_and_verify():
    secret = b"s" * 40
    state, cookie_val = issue_oauth_state(secret, "u-1", "dig:sess", now=1000)
    assert verify_oauth_state(secret, state, cookie_val, "u-1", "dig:sess", now=1000)
    assert not verify_oauth_state(secret, state + "x", cookie_val, "u-1", "dig:sess", now=1000)
    assert not verify_oauth_state(secret, state, cookie_val, "u-2", "dig:sess", now=1000)
    assert not verify_oauth_state(secret, state, cookie_val, "u-1", "dig:other", now=1000)
    assert not verify_oauth_state(
        secret, state, cookie_val, "u-1", "dig:sess", now=1000 + STATE_TTL_SECONDS + 1
    )


def test_start_github_oauth_requires_configuration():
    app, _store, settings = _build_app(configured=False)
    cookies, headers = _csrf_headers(settings, "sess-1")
    client = TestClient(app, base_url="http://127.0.0.1:8000", cookies=cookies)
    resp = client.post("/api/v1/auth/github/oauth/start", headers=headers, json={})
    assert resp.status_code == 503


def test_github_oauth_start_callback_and_unlink_flow():
    app, store, settings = _build_app(configured=True)
    app.state.github_oauth_exchange = lambda cid, sec, code, redir: (
        "andangbuon2607",
        998877,
        "https://avatars.githubusercontent.com/u/998877",
    )
    cookies, headers = _csrf_headers(settings, "sess-1")
    client = TestClient(app, base_url="http://127.0.0.1:8000", cookies=cookies)

    # 1. Start OAuth
    start = client.post("/api/v1/auth/github/oauth/start", headers=headers, json={})
    assert start.status_code == 200
    auth_url = start.json()["authorize_url"]
    parsed = urlsplit(auth_url)
    assert parsed.netloc == "github.com"
    params = parse_qs(parsed.query)
    assert params["client_id"] == ["gh_client_123"]
    assert params["redirect_uri"] == ["http://127.0.0.1:5173/api/v1/auth/github/oauth/callback"]
    assert params["state"][0]

    # 2. Invalid state is rejected
    bad = client.get(
        "/api/v1/auth/github/oauth/callback?code=abc&state=wrong",
        follow_redirects=False,
    )
    assert bad.status_code == 303
    assert bad.headers["location"].endswith("/app/account?github_oauth=invalid_state")

    # 3. Re-issue valid state and complete callback
    start2 = client.post("/api/v1/auth/github/oauth/start", headers=headers, json={})
    state2 = parse_qs(urlsplit(start2.json()["authorize_url"]).query)["state"][0]
    ok = client.get(
        f"/api/v1/auth/github/oauth/callback?code=goodcode&state={state2}",
        follow_redirects=False,
    )
    assert ok.status_code == 303
    assert ok.headers["location"] == "http://127.0.0.1:5173/app/account?github_oauth=verified"
    assert store.tx.user.github_verified is True
    assert store.tx.user.github_user_id == 998877

    # 4. Updating display_name with same github_login preserves github_verified=True
    patched = client.patch(
        "/api/v1/auth/me",
        headers=headers,
        json={"display_name": "New Name", "github_profile": "andangbuon2607"},
    )
    assert patched.status_code == 200
    assert patched.json()["github_verified"] is True

    # 5. Unlink clears github fields and resets github_verified
    unlinked = client.delete("/api/v1/auth/github", headers=headers)
    assert unlinked.status_code == 200
    body = unlinked.json()
    assert body["github_login"] is None
    assert body["github_user_id"] is None
    assert body["github_avatar_url"] is None
    assert body["github_verified"] is False


def test_direct_github_and_google_oauth_login_create_verified_session():
    class _LoginTx(_FakeTx):
        def __init__(self, initial: User):
            super().__init__(initial)
            self.users = {initial.id: initial}
            self.sessions: list[tuple[str, str]] = []

        def take_limit(self, _key, _start, _limit):
            return True

        def user_by_email(self, email):
            return next((u for u in self.users.values() if u.email == email), None)

        def user_by_github_id(self, gid):
            return next(
                (u for u in self.users.values() if u.github_user_id == gid and u.github_verified),
                None,
            )

        def user_by_id(self, user_id):
            return self.users.get(user_id)

        def insert_user(self, user):
            if self.user_by_email(user.email):
                return False
            self.users[user.id] = user
            return True

        def set_verified(self, user_id):
            u = self.users[user_id]
            self.users[user_id] = User(
                u.id,
                u.email,
                u.display_name,
                u.password_hash,
                True,
                u.enabled,
                u.github_login,
                u.github_user_id,
                u.github_avatar_url,
                u.github_verified,
            )

        def set_github_profile(self, user_id, login, gid, avatar, github_verified=False):
            u = self.users[user_id]
            self.users[user_id] = User(
                u.id,
                u.email,
                u.display_name,
                u.password_hash,
                u.verified,
                u.enabled,
                login,
                gid,
                avatar,
                bool(github_verified) and login is not None and gid is not None,
            )

        def create_session(self, digest, user_id, _expires):
            self.sessions.append((digest, user_id))

        def revoke_session(self, _digest):
            pass

    base_user = User("u-1", "existing@example.com", "Existing", "hash", True, True)
    tx = _LoginTx(base_user)

    class _LoginStore:
        @contextmanager
        def transaction(self):
            yield tx

    service = AuthService(_LoginStore(), _NoopHasher(), _NoopMailer(), digest=lambda s: f"d:{s}")
    settings = AuthSettings(
        frontend_origin="http://127.0.0.1:5173",
        csrf_secret=b"x" * 40,
        local_http=True,
        github_oauth_client_id="gh_id",
        github_oauth_client_secret=b"gh_sec",
        google_oauth_client_id="goog_id",
        google_oauth_client_secret=b"goog_sec",
    )
    app = FastAPI()

    @app.exception_handler(AuthFailure)
    def _handle(_request, exc: AuthFailure):
        return JSONResponse(status_code=exc.status, content={"code": exc.code, "message": exc.code})

    app.state.auth_settings = settings
    app.state.auth_service = service
    app.state.github_oauth_login_exchange = lambda *_a: (
        "octocat",
        555111,
        "https://avatars.githubusercontent.com/u/555111",
        "octo@example.com",
        "Octo Cat",
    )
    app.state.google_oauth_exchange = lambda *_a: ("googleuser@example.com", "Google User")
    app.include_router(auth_router())

    client = TestClient(app, base_url="http://127.0.0.1:5173")
    csrf = CsrfSigner(settings.csrf_secret).issue("")
    client.cookies.set(settings.csrf_cookie, csrf)
    headers = {"Origin": settings.frontend_origin, "X-CSRF-Token": csrf}

    # Direct GitHub Login reuses /github/oauth/callback
    gh_start = client.post("/api/v1/auth/oauth/github/login", headers=headers, json={})
    assert gh_start.status_code == 200
    gh_qs = parse_qs(urlsplit(gh_start.json()["authorize_url"]).query)
    assert gh_qs["redirect_uri"] == ["http://127.0.0.1:5173/api/v1/auth/github/oauth/callback"]
    assert "user:email" in gh_qs["scope"][0]

    gh_cb = client.get(
        f"/api/v1/auth/github/oauth/callback?code=c1&state={gh_qs['state'][0]}",
        follow_redirects=False,
    )
    assert gh_cb.status_code == 303
    assert gh_cb.headers["location"] == "http://127.0.0.1:5173/app"
    assert settings.session_cookie in gh_cb.cookies
    created_gh = tx.user_by_email("octo@example.com")
    assert created_gh is not None and created_gh.verified and created_gh.github_verified

    # Direct Google Login
    client.cookies.clear()
    csrf2 = CsrfSigner(settings.csrf_secret).issue("")
    client.cookies.set(settings.csrf_cookie, csrf2)
    headers2 = {"Origin": settings.frontend_origin, "X-CSRF-Token": csrf2}
    g_start = client.post("/api/v1/auth/oauth/google/login", headers=headers2, json={})
    assert g_start.status_code == 200
    g_qs = parse_qs(urlsplit(g_start.json()["authorize_url"]).query)
    assert g_qs["redirect_uri"] == ["http://127.0.0.1:5173/api/v1/auth/google/oauth/callback"]

    g_cb = client.get(
        f"/api/v1/auth/google/oauth/callback?code=c2&state={g_qs['state'][0]}",
        follow_redirects=False,
    )
    assert g_cb.status_code == 303
    assert g_cb.headers["location"] == "http://127.0.0.1:5173/app"
    assert settings.session_cookie in g_cb.cookies
    created_g = tx.user_by_email("googleuser@example.com")
    assert created_g is not None and created_g.verified and created_g.display_name == "Google User"
