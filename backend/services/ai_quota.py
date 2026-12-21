from datetime import UTC, date, datetime
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from models import AiUsage
from settings import settings


def _today():
    return datetime.now(UTC).date()


async def get_usage(db: AsyncSession, user_id: UUID) -> int:
    result = await db.execute(
        select(AiUsage.count).where(AiUsage.user_id == user_id, AiUsage.day == _today())
    )
    return result.scalar_one_or_none() or 0


async def consume(db: AsyncSession, user_id: UUID) -> date:
    """Take one AI call from today's quota or raise 429.

    Single upsert with a guard, so parallel requests cannot overshoot the limit.
    """
    day = _today()
    # signups are free and unverified, so cap the whole site to stay on the free AI tier
    total = await db.execute(select(func.sum(AiUsage.count)).where(AiUsage.day == day))
    if (total.scalar_one() or 0) >= settings.AI_GLOBAL_DAILY_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="The AI is at today's limit for everyone, try again tomorrow",
        )
    stmt = (
        insert(AiUsage)
        .values(user_id=user_id, day=day, count=1)
        .on_conflict_do_update(
            index_elements=[AiUsage.user_id, AiUsage.day],
            set_={"count": AiUsage.count + 1},
            where=AiUsage.count < settings.AI_DAILY_LIMIT,
        )
        .returning(AiUsage.count)
    )
    result = await db.execute(stmt)
    await db.commit()
    if result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Daily AI limit reached, try again tomorrow",
        )
    return day


async def refund(db: AsyncSession, user_id: UUID, day: date) -> None:
    """Give the call back when we failed, not the user.

    Takes the charged day, a call that crosses midnight refunds the right row.
    """
    await db.rollback()  # the failure may have left the session unusable
    await db.execute(
        update(AiUsage)
        .where(AiUsage.user_id == user_id, AiUsage.day == day, AiUsage.count > 0)
        .values(count=AiUsage.count - 1)
    )
    await db.commit()
