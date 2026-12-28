import uuid
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Depends, HTTPException, Response, status
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from db import get_db
from models import RefreshToken, User
from schemas.auth_schemas.auth import (
    LoginInputSchema,
    LoginOutputSchema,
    SignupInputSchema,
)
from schemas.common import ErrorResponseSchema
from settings import settings
from utils.helpers import hash_password, verify_password
from utils.logger import get_logger

logger = get_logger()
# unknown emails still pay for one hash check, so response time cannot list accounts
_DUMMY_HASH = hash_password("not-a-real-password")
# auto_error off so a missing token is 401, not 403
security = HTTPBearer(auto_error=False)


class Auth:
    def __init__(self, db: AsyncSession = Depends(get_db)):
        self.db = db

    async def signup(self, payload: SignupInputSchema) -> Response:
        try:
            user = User(
                first_name=payload.first_name,
                last_name=payload.last_name,
                email=payload.email,
                hashed_password=hash_password(payload.password),
            )
            self.db.add(user)
            await self.db.commit()
        except IntegrityError:
            await self.db.rollback()
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content=ErrorResponseSchema(detail="Email already exists").model_dump(),
            )
        return Response(status_code=status.HTTP_201_CREATED)

    async def login(self, payload: LoginInputSchema) -> LoginOutputSchema:
        result = await self.db.execute(select(User).where(User.email == payload.email))
        user = result.scalar_one_or_none()
        hashed = user.hashed_password if user else _DUMMY_HASH
        if not verify_password(hashed, payload.password) or user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
            )
        return await self._generate_token_pair(user)

    async def _generate_token_pair(self, user: User) -> LoginOutputSchema:
        jti: uuid.UUID = uuid.uuid4()
        access_token = await self._generate_access_token(str(user.id), jti)
        refresh_token = await self._generate_refresh_token(str(user.id), jti)
        # Store the refresh token in db
        # every page load rotates a token, drop the dead ones so the table stays small
        await self.db.execute(
            delete(RefreshToken).where(
                RefreshToken.user_id == user.id,
                or_(
                    RefreshToken.is_blacklisted == True,  # noqa: E712
                    RefreshToken.expires_at < datetime.now(UTC),
                ),
            )
        )
        refresh_token_retry = RefreshToken(
            user_id=user.id,
            jti=jti,
            expires_at=datetime.now(UTC)
            + timedelta(minutes=settings.JWT_REFRESH_EXPIRATION_MINUTES),
        )
        self.db.add(refresh_token_retry)
        await self.db.commit()
        logger.info("Token pair generated", extra={"user_id": str(user.id)})
        return LoginOutputSchema(access=access_token, refresh=refresh_token)

    async def _generate_refresh_token(self, user_id: str, jti: uuid.UUID) -> str:
        expire = datetime.now(UTC) + timedelta(
            minutes=settings.JWT_REFRESH_EXPIRATION_MINUTES
        )
        payload = {
            "sub": str(user_id),
            "exp": expire,
            "type": "refresh",
            "jti": str(jti),
        }
        return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")

    async def _generate_access_token(self, user_id: str, jti: uuid.UUID) -> str:
        expire = datetime.now(UTC) + timedelta(
            minutes=settings.JWT_ACCESS_EXPIRATION_MINUTES
        )
        payload = {
            "sub": str(user_id),
            "exp": expire,
            "type": "access",
            "jti": str(jti),
        }
        return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")

    async def refresh(self, refresh_token: str) -> LoginOutputSchema:
        try:
            current_token = jwt.decode(
                refresh_token, settings.JWT_SECRET, algorithms=["HS256"]
            )
            if current_token.get("type") != "refresh":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token type",
                )
            user_id = current_token.get("sub")
            if not user_id:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token does not contain subject",
                )
            jti = current_token.get("jti")
            if not jti:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token does not contain jti",
                )
            result = await self.db.execute(select(User).where(User.id == user_id))
            user = result.unique().scalar_one_or_none()
            if user is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found"
                )
            current_tokens = await self.db.execute(
                select(RefreshToken)
                .where(
                    RefreshToken.user_id == user.id,
                    RefreshToken.jti == jti,
                    RefreshToken.is_blacklisted == False,  # noqa: E712
                )
                # lock the row so two parallel refreshes cannot both rotate it
                .with_for_update()
            )
            cts = current_tokens.scalars().all()
            if not cts:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Refresh token not found or blacklisted",
                )
            for ct in cts:
                ct.is_blacklisted = True
            await self.db.commit()
            # Generate new access and refresh tokens
            new_tokens = await self._generate_token_pair(user)
            logger.info(
                "Tokens refreshed successfully",
                extra={"user_id": str(user.id), "jti": str(jti)},
            )
            return new_tokens
        except jwt.ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has expired"
            )
        except jwt.PyJWTError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
            )

    async def logout(self, refresh_token: str) -> None:
        try:
            current_token = jwt.decode(
                refresh_token, settings.JWT_SECRET, algorithms=["HS256"]
            )
            if current_token.get("type") != "refresh":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="invalid token type",
                )
            user_id = current_token.get("sub")
            if not user_id:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token does not contain subject",
                )
            jti = current_token.get("jti")
            if not jti:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token does not contain jti",
                )
            result = await self.db.execute(select(User).where(User.id == user_id))
            user = result.unique().scalar_one_or_none()
            if user is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found"
                )
            current_tokens = await self.db.execute(
                select(RefreshToken).where(
                    RefreshToken.user_id == user.id,
                    RefreshToken.jti == jti,
                    RefreshToken.is_blacklisted == False,  # noqa: E712
                )
            )
            cts = current_tokens.scalars().all()
            if not cts:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Refresh token not found or blacklisted",
                )
            for ct in cts:
                ct.is_blacklisted = True
            await self.db.commit()
            logger.info("User logged out successfully", extra={"user_id": str(user.id)})

        except jwt.ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has expired"
            )
        except jwt.PyJWTError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
            )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )
    token = credentials.credentials
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
        if payload.get("type") != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type",
            )
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token does not contain subject",
            )
        # the access token shares its refresh token's jti: logout or rotation kills both
        result = await db.execute(
            select(User)
            .join(RefreshToken, RefreshToken.user_id == User.id)
            .where(
                User.id == user_id,
                RefreshToken.jti == payload.get("jti"),
                RefreshToken.is_blacklisted == False,  # noqa: E712
            )
        )
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Session has ended"
            )
        return user
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has expired"
        )
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token"
        )
