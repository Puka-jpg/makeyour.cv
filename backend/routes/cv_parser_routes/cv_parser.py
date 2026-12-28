from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from db import get_db
from dependencies.auth_dependencies.auth import get_current_user
from models import (
    Education,
    Experience,
    PersonalInfo,
    Project,
    Summary,
    TechnicalSkill,
    User,
)
from schemas.ai_schemas.parsed_cv import ParsedCV
from schemas.common import ErrorResponseSchema
from services import ai_quota
from services.cv_parser import CVFileError, parse_cv
from services.llm import LLMError
from settings import settings
from utils.constants import AI_IP_RATE_LIMIT
from utils.limiter import limiter
from utils.logger import get_logger
from utils.model_update import fit_strings

router = APIRouter()
logger = get_logger()


def parse_date(date_str: Optional[str]) -> Optional[date]:
    """YYYY-MM-DD, or YYYY-MM as the 1st of the month. Anything else is dropped."""
    if not date_str:
        return None
    try:
        return date.fromisoformat(date_str)
    except ValueError:
        pass
    try:
        return date.fromisoformat(f"{date_str}-01")
    except ValueError:
        return None


async def replace_profile(db: AsyncSession, user: User, cv: ParsedCV) -> None:
    """A new upload replaces the imported sections, so re-uploading never duplicates."""
    for model in (Education, Experience, Project, TechnicalSkill, Summary):
        await db.execute(delete(model).where(model.user_id == user.id))

    p = cv.personal_info
    if p:
        result = await db.execute(
            select(PersonalInfo).where(PersonalInfo.user_id == user.id)
        )
        info = result.scalar_one_or_none() or PersonalInfo(user_id=user.id)
        info.full_name = (
            p.full_name or info.full_name or f"{user.first_name} {user.last_name}"
        )
        info.email = p.email or info.email or user.email
        info.phone = p.phone
        info.location = p.location
        info.linkedin_url = p.linkedin_url
        info.github_url = p.github_url
        info.portfolio_url = p.portfolio_url
        # the editor and the pdf show one link, the website field
        info.website_url = p.website_url or p.portfolio_url
        info.professional_title = p.professional_title
        db.add(info)

    if cv.summary:
        db.add(Summary(user_id=user.id, summary_text=cv.summary, is_ai_generated=False))

    for i, edu in enumerate(cv.education):
        db.add(
            Education(
                user_id=user.id,
                institution_name=edu.institution_name or "Institution",
                degree=edu.degree or "Degree",
                field_of_study=edu.field_of_study,
                start_date=parse_date(edu.start_date),
                end_date=parse_date(edu.end_date),
                is_current=bool(edu.is_current),
                grade=edu.grade,
                location=edu.location,
                description=edu.description,
                display_order=i,
            )
        )

    for i, exp in enumerate(cv.experiences):
        db.add(
            Experience(
                user_id=user.id,
                job_title=exp.job_title or "Job title",
                company_name=exp.company_name or "Company",
                location=exp.location,
                employment_type=exp.employment_type,
                # column is required; today flags it for the user to fix
                start_date=parse_date(exp.start_date) or date.today(),
                end_date=parse_date(exp.end_date),
                is_current=bool(exp.is_current),
                description=exp.description,
                achievements=exp.achievements,
                technologies_used=exp.technologies_used,
                display_order=i,
            )
        )

    for i, proj in enumerate(cv.projects):
        db.add(
            Project(
                user_id=user.id,
                project_name=proj.project_name or "Project",
                description=proj.description or "",
                highlights=proj.highlights,
                project_url=proj.project_url,
                github_url=proj.github_url,
                start_date=parse_date(proj.start_date),
                end_date=parse_date(proj.end_date),
                technologies_used=proj.technologies_used,
                display_order=i,
            )
        )

    if cv.skills:
        db.add(TechnicalSkill(user_id=user.id, category="Skills", skills=cv.skills))

    # the model may hand back a 30 char phone or a 600 char title
    for row in db.new:
        fit_strings(row)
    await db.commit()


@router.post(
    "/upload_cv/",
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": ErrorResponseSchema},
        status.HTTP_429_TOO_MANY_REQUESTS: {"model": ErrorResponseSchema},
        status.HTTP_502_BAD_GATEWAY: {"model": ErrorResponseSchema},
    },
)
@limiter.limit(AI_IP_RATE_LIMIT)
async def upload_cv(
    request: Request,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    contents = await file.read(settings.UPLOAD_MAX_BYTES + 1)
    if len(contents) > settings.UPLOAD_MAX_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File is larger than {settings.UPLOAD_MAX_BYTES // (1024 * 1024)}MB",
        )
    # trust the bytes, not the client's content-type
    if not contents.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are supported",
        )

    day = await ai_quota.consume(db, current_user.id)
    try:
        cv = await parse_cv(contents)
        await replace_profile(db, current_user, cv)
    except CVFileError as e:
        await ai_quota.refund(db, current_user.id, day)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except LLMError as e:
        await ai_quota.refund(db, current_user.id, day)
        logger.error(
            "CV parse failed", extra={"user_id": str(current_user.id), "error": str(e)}
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not read your CV right now, please try again",
        )
    except Exception:
        await ai_quota.refund(db, current_user.id, day)
        raise

    logger.info("CV parsed", extra={"user_id": str(current_user.id)})
    return {
        "message": "CV parsed and saved successfully",
        "parsed_summary": {
            "personal_info": cv.personal_info is not None,
            "education_count": len(cv.education),
            "experience_count": len(cv.experiences),
            "project_count": len(cv.projects),
            "skills_count": len(cv.skills),
        },
    }
