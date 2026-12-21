import asyncio
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from db import sessionmanager
from models import User
from services import ai_quota
from settings import settings


async def _user_id() -> uuid.UUID:
    assert sessionmanager.session_factory
    async with sessionmanager.session_factory() as db:
        user = User(
            first_name="Q",
            last_name="Q",
            email=f"q-{uuid.uuid4().hex[:10]}@example.com",
            hashed_password="x",
        )
        db.add(user)
        await db.commit()
        return (
            await db.execute(select(User.id).where(User.id == user.id))
        ).scalar_one()


async def _try_consume(user_id: uuid.UUID) -> bool:
    assert sessionmanager.session_factory
    async with sessionmanager.session_factory() as db:
        try:
            await ai_quota.consume(db, user_id)
            return True
        except HTTPException as e:
            assert e.status_code == 429
            return False


@pytest.mark.anyio
async def test_parallel_calls_never_exceed_daily_limit():
    sessionmanager.init_db()
    try:
        user_id = await _user_id()
        results = await asyncio.gather(
            *(_try_consume(user_id) for _ in range(settings.AI_DAILY_LIMIT + 4))
        )
        assert sum(results) == settings.AI_DAILY_LIMIT
        assert sessionmanager.session_factory
        async with sessionmanager.session_factory() as db:
            await ai_quota.refund(db, user_id, ai_quota._today())
            assert await ai_quota.get_usage(db, user_id) == settings.AI_DAILY_LIMIT - 1
    finally:
        await sessionmanager.close()
