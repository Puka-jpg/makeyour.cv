from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from db import get_db
from dependencies.auth_dependencies.auth import get_current_user
from models import User
from schemas.ai_schemas.tailor import TailorInputSchema, TailorOutputSchema
from schemas.common import ErrorResponseSchema
from schemas.profile_schemas import AiUsageSchema
from services import ai_quota
from services.llm import LLMError
from services.profile import load_profile
from services.tailor import tailor
from settings import settings
from utils.constants import AI_IP_RATE_LIMIT
from utils.limiter import limiter
from utils.logger import get_logger

router = APIRouter()
logger = get_logger()


@router.post(
    "/tailor",
    responses={
        status.HTTP_429_TOO_MANY_REQUESTS: {"model": ErrorResponseSchema},
        status.HTTP_502_BAD_GATEWAY: {"model": ErrorResponseSchema},
    },
)
@limiter.limit(AI_IP_RATE_LIMIT)
async def tailor_resume(
    request: Request,
    payload: TailorInputSchema,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TailorOutputSchema:
    profile = await load_profile(db, current_user.id)
    if not (profile.summary or profile.experiences or profile.projects):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Add a summary, experience or project first",
        )
    day = await ai_quota.consume(db, current_user.id)
    try:
        result = await tailor(profile, payload.job_description)
    except Exception as e:
        await ai_quota.refund(db, current_user.id, day)
        if not isinstance(e, LLMError):
            raise
        logger.error(
            "Tailor failed", extra={"user_id": str(current_user.id), "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not tailor right now, please try again",
        )
    return result


@router.get("/usage")
async def get_ai_usage(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AiUsageSchema:
    used = await ai_quota.get_usage(db, current_user.id)
    return AiUsageSchema(used=used, limit=settings.AI_DAILY_LIMIT)
