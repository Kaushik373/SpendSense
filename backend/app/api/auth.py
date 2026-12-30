"""Login, logout and "who am I". The session is a JWT in an httpOnly cookie."""

from fastapi import APIRouter, Response

from app.api.deps import SESSION_COOKIE, AuthServiceDep, CurrentUser, SettingsDep
from app.schemas.ledger import LoginRequest, LoginResponse, MeResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
async def login(
    body: LoginRequest, response: Response, auth: AuthServiceDep, settings: SettingsDep
) -> LoginResponse:
    session = await auth.login(body.email, body.password)  # AuthenticationError -> 401
    # httponly: JavaScript in the page can't read it (so a script injected into the page
    # can't steal it). samesite=lax: other websites can't make your browser send it on a POST.
    response.set_cookie(
        SESSION_COOKIE,
        session.token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        expires=session.expires_at,
        path="/",
    )
    # The token is also in the body for server-side callers (our Next.js server), which
    # store it in their own httpOnly cookie. It never reaches browser JavaScript.
    return LoginResponse(token=session.token, expires_at=session.expires_at)


@router.post("/logout", status_code=204)
async def logout() -> Response:
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@router.get("/me", response_model=MeResponse)
async def me(user: CurrentUser) -> MeResponse:
    return MeResponse.model_validate(user)
