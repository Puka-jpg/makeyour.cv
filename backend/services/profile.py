from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from models import User
from schemas.profile_schemas import ProfileSchema

_SECTIONS = (
    User.personal_info,
    User.summary,
    User.education,
    User.experiences,
    User.projects,
    User.technical_skills,
    User.certifications,
    User.publications,
    User.custom_sections,
)


async def load_profile(db: AsyncSession, user_id: UUID) -> ProfileSchema:
    result = await db.execute(
        select(User)
        .where(User.id == user_id)
        .options(*(selectinload(s) for s in _SECTIONS))
        # the user row may already sit in the session without its sections loaded
        .execution_options(populate_existing=True)
    )
    profile = ProfileSchema.model_validate(result.scalar_one())
    for name in (
        "education",
        "experiences",
        "projects",
        "technical_skills",
        "certifications",
        "publications",
        "custom_sections",
    ):
        # created_at breaks ties, postgres row order moves on every update
        getattr(profile, name).sort(key=lambda i: (i.display_order, i.created_at))
    return profile
