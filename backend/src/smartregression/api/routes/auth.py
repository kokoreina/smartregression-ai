"""Thin same-origin account transport; no credentials in errors or access URLs."""

from typing import Annotated
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse

from smartregression.adapters.auth_security import CsrfSigner, PendingVerifySigner
from smartregression.adapters.github_oauth import (
    STATE_TTL_SECONDS,
    GithubOAuthError,
    build_authorize_url,
    build_login_authorize_url,
    exchange_code_for_login,
    exchange_code_for_profile,
    issue_login_state,
    issue_oauth_state,
    verify_login_state,
    verify_oauth_state,
)
from smartregression.adapters.google_oauth import (
    GoogleOAuthError,
    build_google_authorize_url,
    exchange_google_code,
)
from smartregression.application.auth import AuthFailure, AuthService
from smartregression.auth_config import AuthSettings
from smartregression.contracts.auth import (
    AuthErrorResponse,
    AuthMessage,
    CsrfToken,
    CurrentUser,
    EmailInput,
    GithubOAuthStart,
    Login,
    PasswordChange,
    PasswordReset,
    ProfileUpdate,
    Registration,
    TokenInput,
)

NEUTRAL = "Đã tiếp nhận yêu cầu. Nếu thông tin phù hợp, hãy kiểm tra hộp thư và thư rác."


def auth_router() -> APIRouter:
    router = APIRouter(
        prefix="/api/v1/auth",
        tags=["account"],
        responses={
            status: {"model": AuthErrorResponse} for status in (400, 401, 403, 422, 429, 503)
        },
    )

    def configuration(request: Request) -> AuthSettings:
        value = getattr(request.app.state, "auth_settings", None)
        if value is None:
            raise AuthFailure("authentication_unavailable", 503)
        host = request.url.hostname
        expected = urlsplit(value.frontend_origin).hostname
        if host != expected and not (value.local_http and host in {"localhost", "127.0.0.1"}):
            raise AuthFailure("invalid_host", 403)
        return value

    def service(request: Request) -> AuthService:
        value = getattr(request.app.state, "auth_service", None)
        if value is None:
            raise AuthFailure("authentication_unavailable", 503)
        return value

    def session(request: Request, settings: AuthSettings) -> str:
        return request.cookies.get(settings.session_cookie, "")

    def csrf(request: Request, settings: Annotated[AuthSettings, Depends(configuration)]):
        if request.headers.get("origin") != settings.frontend_origin:
            raise AuthFailure("invalid_origin", 403)
        if not CsrfSigner(settings.csrf_secret).valid(
            request.cookies.get(settings.csrf_cookie, ""),
            request.headers.get("x-csrf-token", ""),
            session(request, settings),
        ):
            raise AuthFailure("csrf_invalid", 403)

    def cookie(response: Response, name: str, value: str, age: int | None, settings: AuthSettings):
        response.set_cookie(
            name,
            value,
            max_age=age,
            httponly=True,
            secure=not settings.local_http,
            samesite="lax",
            path="/",
        )

    def rotate(response: Response, settings: AuthSettings, session_value: str):
        value = CsrfSigner(settings.csrf_secret).issue(session_value)
        cookie(response, settings.csrf_cookie, value, CsrfSigner.ttl, settings)

    def ip(request: Request) -> str:
        # Uvicorn must run with --no-proxy-headers until a trusted proxy is configured.
        return request.client.host if request.client else "unknown"

    @router.get("/csrf", response_model=CsrfToken)
    def get_csrf(
        request: Request,
        response: Response,
        settings: Annotated[AuthSettings, Depends(configuration)],
    ):
        signer = CsrfSigner(settings.csrf_secret)
        current = request.cookies.get(settings.csrf_cookie, "")
        sid = session(request, settings)
        value = current if signer.valid(current, current, sid) else signer.issue(sid)
        cookie(response, settings.csrf_cookie, value, signer.ttl, settings)
        return CsrfToken(token=value)

    @router.post(
        "/register", status_code=202, response_model=AuthMessage, dependencies=[Depends(csrf)]
    )
    def register(
        body: Registration,
        request: Request,
        response: Response,
        auth: Annotated[AuthService, Depends(service)],
        settings: Annotated[AuthSettings, Depends(configuration)],
    ):
        pending_id = auth.register(
            str(body.email), body.password.get_secret_value(), body.display_name, ip(request)
        )
        signer = PendingVerifySigner(settings.csrf_secret)
        cookie(
            response,
            settings.pending_verify_cookie,
            signer.issue(pending_id or str(uuid4())),
            signer.ttl,
            settings,
        )
        return AuthMessage(message=NEUTRAL)

    @router.post("/login", response_model=CurrentUser, dependencies=[Depends(csrf)])
    def login(
        body: Login,
        request: Request,
        response: Response,
        auth: Annotated[AuthService, Depends(service)],
        settings: Annotated[AuthSettings, Depends(configuration)],
    ):
        user, raw = auth.login(
            str(body.email),
            body.password.get_secret_value(),
            ip(request),
            session(request, settings),
        )
        cookie(response, settings.session_cookie, raw, None, settings)
        rotate(response, settings, raw)
        return user.public()

    @router.post("/logout", response_model=AuthMessage, dependencies=[Depends(csrf)])
    def logout(
        request: Request,
        response: Response,
        auth: Annotated[AuthService, Depends(service)],
        settings: Annotated[AuthSettings, Depends(configuration)],
    ):
        auth.logout(session(request, settings))
        response.delete_cookie(
            settings.session_cookie,
            path="/",
            httponly=True,
            secure=not settings.local_http,
            samesite="lax",
        )
        rotate(response, settings, "")
        return AuthMessage(message="Đã đăng xuất.")

    @router.get("/me", response_model=CurrentUser)
    def me(
        request: Request,
        auth: Annotated[AuthService, Depends(service)],
        settings: Annotated[AuthSettings, Depends(configuration)],
    ):
        return auth.current(session(request, settings)).public()

    @router.patch("/me", response_model=CurrentUser, dependencies=[Depends(csrf)])
    def update_me(
        body: ProfileUpdate,
        request: Request,
        auth: Annotated[AuthService, Depends(service)],
        settings: Annotated[AuthSettings, Depends(configuration)],
    ):
        return auth.profile(
            session(request, settings), body.display_name, body.github_profile
        ).public()

    @router.delete("/github", response_model=CurrentUser, dependencies=[Depends(csrf)])
    def unlink_github(
        request: Request,
        auth: Annotated[AuthService, Depends(service)],
        settings: Annotated[AuthSettings, Depends(configuration)],
    ):
        return auth.unlink_github(session(request, settings)).public()

    @router.post(
        "/github/oauth/start",
        response_model=GithubOAuthStart,
        dependencies=[Depends(csrf)],
    )
    def start_github_oauth(
        request: Request,
        response: Response,
        auth: Annotated[AuthService, Depends(service)],
        settings: Annotated[AuthSettings, Depends(configuration)],
    ):
        if not settings.github_oauth_configured or not settings.github_oauth_client_id:
            raise AuthFailure("github_oauth_not_configured", 503)
        raw_session = session(request, settings)
        user = auth.current(raw_session)
        state, signed_cookie = issue_oauth_state(
            settings.csrf_secret, user.id, auth.digest(raw_session)
        )
        cookie(response, settings.github_state_cookie, signed_cookie, STATE_TTL_SECONDS, settings)
        redirect_uri = f"{settings.frontend_origin}/api/v1/auth/github/oauth/callback"
        return GithubOAuthStart(
            authorize_url=build_authorize_url(settings.github_oauth_client_id, redirect_uri, state)
        )

    @router.post(
        "/oauth/github/login",
        response_model=GithubOAuthStart,
        dependencies=[Depends(csrf)],
    )
    def start_github_login(
        response: Response,
        settings: Annotated[AuthSettings, Depends(configuration)],
    ):
        if not settings.github_oauth_configured or not settings.github_oauth_client_id:
            raise AuthFailure("github_oauth_not_configured", 503)
        state, signed_cookie = issue_login_state(settings.csrf_secret, "github")
        cookie(
            response, settings.github_login_state_cookie, signed_cookie, STATE_TTL_SECONDS, settings
        )
        redirect_uri = f"{settings.frontend_origin}/api/v1/auth/github/oauth/callback"
        return GithubOAuthStart(
            authorize_url=build_login_authorize_url(
                settings.github_oauth_client_id, redirect_uri, state
            )
        )

    @router.post(
        "/oauth/google/login",
        response_model=GithubOAuthStart,
        dependencies=[Depends(csrf)],
    )
    def start_google_login(
        response: Response,
        settings: Annotated[AuthSettings, Depends(configuration)],
    ):
        if not settings.google_oauth_configured or not settings.google_oauth_client_id:
            raise AuthFailure("google_oauth_not_configured", 503)
        state, signed_cookie = issue_login_state(settings.csrf_secret, "google")
        cookie(response, settings.google_state_cookie, signed_cookie, STATE_TTL_SECONDS, settings)
        redirect_uri = f"{settings.frontend_origin}/api/v1/auth/google/oauth/callback"
        return GithubOAuthStart(
            authorize_url=build_google_authorize_url(
                settings.google_oauth_client_id, redirect_uri, state
            )
        )

    @router.get("/google/oauth/callback")
    def finish_google_oauth(
        request: Request,
        auth: Annotated[AuthService, Depends(service)],
        settings: Annotated[AuthSettings, Depends(configuration)],
        code: str = "",
        state: str = "",
        error: str = "",
    ):
        def login_redirect(status: str = "") -> RedirectResponse:
            dest = (
                f"{settings.frontend_origin}/login?oauth_error={status}"
                if status
                else f"{settings.frontend_origin}/app"
            )
            resp = RedirectResponse(url=dest, status_code=303)
            resp.delete_cookie(
                settings.google_state_cookie,
                path="/",
                httponly=True,
                secure=not settings.local_http,
                samesite="lax",
            )
            return resp

        if error:
            return login_redirect("google_cancelled")
        if (
            not settings.google_oauth_configured
            or not settings.google_oauth_client_id
            or not settings.google_oauth_client_secret
        ):
            return login_redirect("google_not_configured")
        cookie_state = request.cookies.get(settings.google_state_cookie, "")
        if not code or not verify_login_state(settings.csrf_secret, state, cookie_state, "google"):
            return login_redirect("invalid_state")
        redirect_uri = f"{settings.frontend_origin}/api/v1/auth/google/oauth/callback"
        exchanger = getattr(request.app.state, "google_oauth_exchange", exchange_google_code)
        try:
            email, display_name = exchanger(
                settings.google_oauth_client_id,
                settings.google_oauth_client_secret,
                code,
                redirect_uri,
            )
            _user, raw = auth.oauth_login(
                email=email,
                display_name=display_name,
                ip=ip(request),
                previous=session(request, settings),
            )
        except GoogleOAuthError as exc:
            return login_redirect(exc.code)
        except AuthFailure:
            return login_redirect("google_failed")
        resp = login_redirect()
        cookie(resp, settings.session_cookie, raw, None, settings)
        rotate(resp, settings, raw)
        return resp

    @router.get("/github/oauth/callback")
    def finish_github_oauth(
        request: Request,
        auth: Annotated[AuthService, Depends(service)],
        settings: Annotated[AuthSettings, Depends(configuration)],
        code: str = "",
        state: str = "",
        error: str = "",
    ):
        login_cookie_state = request.cookies.get(settings.github_login_state_cookie, "")
        if login_cookie_state:

            def login_redirect(status: str = "") -> RedirectResponse:
                dest = (
                    f"{settings.frontend_origin}/login?oauth_error={status}"
                    if status
                    else f"{settings.frontend_origin}/app"
                )
                resp = RedirectResponse(url=dest, status_code=303)
                resp.delete_cookie(
                    settings.github_login_state_cookie,
                    path="/",
                    httponly=True,
                    secure=not settings.local_http,
                    samesite="lax",
                )
                return resp

            if error:
                return login_redirect("github_cancelled")
            if (
                not settings.github_oauth_configured
                or not settings.github_oauth_client_id
                or not settings.github_oauth_client_secret
            ):
                return login_redirect("github_not_configured")
            if not code or not verify_login_state(
                settings.csrf_secret, state, login_cookie_state, "github"
            ):
                return login_redirect("invalid_state")
            redirect_uri = f"{settings.frontend_origin}/api/v1/auth/github/oauth/callback"
            exchanger = getattr(
                request.app.state, "github_oauth_login_exchange", exchange_code_for_login
            )
            try:
                login_name, gid, avatar_url, email, display_name = exchanger(
                    settings.github_oauth_client_id,
                    settings.github_oauth_client_secret,
                    code,
                    redirect_uri,
                )
                _user, raw = auth.oauth_login(
                    email=email,
                    display_name=display_name,
                    ip=ip(request),
                    previous=session(request, settings),
                    github_login=login_name,
                    github_user_id=gid,
                    github_avatar_url=avatar_url,
                )
            except GithubOAuthError as exc:
                return login_redirect(exc.code)
            except AuthFailure:
                return login_redirect("github_failed")
            resp = login_redirect()
            cookie(resp, settings.session_cookie, raw, None, settings)
            rotate(resp, settings, raw)
            return resp

        def redirect(status: str) -> RedirectResponse:
            dest = f"{settings.frontend_origin}/app/account?github_oauth={status}"
            resp = RedirectResponse(url=dest, status_code=303)
            resp.delete_cookie(
                settings.github_state_cookie,
                path="/",
                httponly=True,
                secure=not settings.local_http,
                samesite="lax",
            )
            return resp

        if error:
            return redirect("cancelled")
        if (
            not settings.github_oauth_configured
            or not settings.github_oauth_client_id
            or not settings.github_oauth_client_secret
        ):
            return redirect("not_configured")
        raw_session = session(request, settings)
        try:
            user = auth.current(raw_session)
        except AuthFailure:
            return redirect("auth_required")
        cookie_state = request.cookies.get(settings.github_state_cookie, "")
        if not code or not verify_oauth_state(
            settings.csrf_secret, state, cookie_state, user.id, auth.digest(raw_session)
        ):
            return redirect("invalid_state")
        redirect_uri = f"{settings.frontend_origin}/api/v1/auth/github/oauth/callback"
        exchanger = getattr(request.app.state, "github_oauth_exchange", exchange_code_for_profile)
        try:
            login, gid, avatar_url = exchanger(
                settings.github_oauth_client_id,
                settings.github_oauth_client_secret,
                code,
                redirect_uri,
            )
            auth.verify_github_oauth(raw_session, login, gid, avatar_url)
        except GithubOAuthError, AuthFailure:
            return redirect("failed")
        return redirect("verified")

    @router.post("/verify-email", response_model=AuthMessage, dependencies=[Depends(csrf)])
    def verify(body: TokenInput, auth: Annotated[AuthService, Depends(service)]):
        auth.verify_email(body.token.get_secret_value())
        return AuthMessage(message="Email đã được xác thực. Bạn có thể đăng nhập.")

    @router.get("/verification-status", include_in_schema=False)
    def verification_status(
        request: Request,
        response: Response,
        auth: Annotated[AuthService, Depends(service)],
        settings: Annotated[AuthSettings, Depends(configuration)],
    ):
        raw_cookie = request.cookies.get(settings.pending_verify_cookie, "")
        uid = PendingVerifySigner(settings.csrf_secret).user_id(raw_cookie)
        verified = auth.is_user_verified(uid) if uid else False
        if verified:
            response.delete_cookie(
                settings.pending_verify_cookie,
                path="/",
                httponly=True,
                secure=not settings.local_http,
                samesite="lax",
            )
        return {"verified": verified}

    @router.post(
        "/resend-verification",
        status_code=202,
        response_model=AuthMessage,
        dependencies=[Depends(csrf)],
    )
    def resend(
        body: EmailInput,
        request: Request,
        response: Response,
        auth: Annotated[AuthService, Depends(service)],
        settings: Annotated[AuthSettings, Depends(configuration)],
    ):
        pending_id = auth.request_token(str(body.email), "verify", ip(request))
        signer = PendingVerifySigner(settings.csrf_secret)
        cookie(
            response,
            settings.pending_verify_cookie,
            signer.issue(pending_id or str(uuid4())),
            signer.ttl,
            settings,
        )
        return AuthMessage(message=NEUTRAL)

    @router.post(
        "/forgot-password",
        status_code=202,
        response_model=AuthMessage,
        dependencies=[Depends(csrf)],
    )
    def forgot(body: EmailInput, request: Request, auth: Annotated[AuthService, Depends(service)]):
        auth.request_token(str(body.email), "reset", ip(request))
        return AuthMessage(message=NEUTRAL)

    def clear_session(response: Response, settings: AuthSettings):
        response.delete_cookie(
            settings.session_cookie,
            path="/",
            httponly=True,
            secure=not settings.local_http,
            samesite="lax",
        )
        rotate(response, settings, "")

    @router.post("/reset-password", response_model=AuthMessage, dependencies=[Depends(csrf)])
    def reset(
        body: PasswordReset,
        response: Response,
        auth: Annotated[AuthService, Depends(service)],
        settings: Annotated[AuthSettings, Depends(configuration)],
    ):
        auth.reset(body.token.get_secret_value(), body.password.get_secret_value())
        clear_session(response, settings)
        return AuthMessage(message="Mật khẩu đã đổi. Hãy đăng nhập lại.")

    @router.post("/change-password", response_model=AuthMessage, dependencies=[Depends(csrf)])
    def change(
        body: PasswordChange,
        request: Request,
        response: Response,
        auth: Annotated[AuthService, Depends(service)],
        settings: Annotated[AuthSettings, Depends(configuration)],
    ):
        auth.change_password(
            session(request, settings),
            body.current_password.get_secret_value(),
            body.password.get_secret_value(),
            ip(request),
        )
        clear_session(response, settings)
        return AuthMessage(message="Mật khẩu đã đổi. Tất cả phiên cũ đã được thu hồi.")

    return router
