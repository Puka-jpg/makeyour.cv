from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status

from dependencies.auth_dependencies.auth import Auth
from schemas.auth_schemas.auth import (
    AccessTokenSchema,
    LoginInputSchema,
    SignupInputSchema,
)
from schemas.common import ErrorResponseSchema
from settings import settings
from utils.constants import (
    AUTH_RATE_LIMIT,
    REFRESH_COOKIE_NAME,
    REFRESH_COOKIE_PATH,
    REFRESH_RATE_LIMIT,
)
from utils.limiter import limiter
from utils.logger import get_logger

logger = get_logger()


router = APIRouter()


def _set_refresh_cookie(response: Response, refresh_token: str) -> None:
    # httpOnly so page scripts, and any XSS, can never read it
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=settings.JWT_REFRESH_EXPIRATION_MINUTES * 60,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )


def _require_cookie(refresh_token: str | None) -> str:
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )
    return refresh_token


@router.post(
    path="/signup",
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_201_CREATED: {"description": "User created successfully"},
        status.HTTP_409_CONFLICT: {
            "model": ErrorResponseSchema,
            "description": "Email already exists",
        },
    },
)
@limiter.limit(AUTH_RATE_LIMIT)
async def signup(
    request: Request,
    payload: SignupInputSchema,
    auth: Annotated[Auth, Depends(Auth)],
) -> Response:
    res = await auth.signup(payload)
    logger.info("User signup attempt", extra={"status": res.status_code})
    return res


@router.post(
    path="/login",
    responses={
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponseSchema,
            "description": "Invalid credentials",
        },
    },
)
@limiter.limit(AUTH_RATE_LIMIT)
async def login(
    request: Request,
    response: Response,
    payload: LoginInputSchema,
    auth: Annotated[Auth, Depends(Auth)],
) -> AccessTokenSchema:
    tokens = await auth.login(payload)
    _set_refresh_cookie(response, tokens.refresh)
    return AccessTokenSchema(access=tokens.access)


@router.post(
    path="/refresh",
    responses={
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponseSchema,
            "description": "Missing, expired or revoked refresh token",
        },
    },
)
@limiter.limit(REFRESH_RATE_LIMIT)
async def refresh(
    request: Request,
    response: Response,
    auth: Annotated[Auth, Depends(Auth)],
    refresh_token: Annotated[str | None, Cookie(alias=REFRESH_COOKIE_NAME)] = None,
) -> AccessTokenSchema:
    tokens = await auth.refresh(_require_cookie(refresh_token))
    _set_refresh_cookie(response, tokens.refresh)
    return AccessTokenSchema(access=tokens.access)


@router.post(
    path="/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        status.HTTP_401_UNAUTHORIZED: {
            "model": ErrorResponseSchema,
            "description": "Invalid refresh token",
        },
    },
)
async def logout(
    response: Response,
    auth: Annotated[Auth, Depends(Auth)],
    refresh_token: Annotated[str | None, Cookie(alias=REFRESH_COOKIE_NAME)] = None,
) -> None:
    response.delete_cookie(REFRESH_COOKIE_NAME, path=REFRESH_COOKIE_PATH)
    await auth.logout(_require_cookie(refresh_token))
