from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from db import get_db
from dependencies.auth_dependencies.auth import get_current_user
from models import User
from schemas.profile_schemas import AiUsageSchema, ProfileSchema
from services import ai_quota
from services.profile import load_profile
from settings import settings

router = APIRouter()


@router.get("/profile")
async def get_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProfileSchema:
    return await load_profile(db, current_user.id)


@router.get("/ai/usage")
async def get_ai_usage(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AiUsageSchema:
    used = await ai_quota.get_usage(db, current_user.id)
    return AiUsageSchema(used=used, limit=settings.AI_DAILY_LIMIT)
