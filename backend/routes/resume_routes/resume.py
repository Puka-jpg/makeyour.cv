from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from db import get_db
from dependencies.auth_dependencies.auth import get_current_user
from models import User
from schemas.common import ErrorResponseSchema
from services.profile import load_profile
from services.resume_pdf import (
    THEMES,
    ClientGoneError,
    RenderError,
    build_document,
    render_pdf,
)

router = APIRouter()


class ThemesSchema(BaseModel):
    themes: list[str]


class PdfInputSchema(BaseModel):
    theme: str = THEMES[0]


@router.get("/themes")
async def get_themes() -> ThemesSchema:
    return ThemesSchema(themes=THEMES)


@router.post(
    "/pdf",
    response_class=Response,
    responses={
        status.HTTP_200_OK: {"content": {"application/pdf": {}}},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponseSchema},
    },
)
async def get_pdf(
    payload: PdfInputSchema,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    if payload.theme not in THEMES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Unknown theme")
    profile = await load_profile(db, current_user.id)
    doc = build_document(
        profile, f"{current_user.first_name} {current_user.last_name}", payload.theme
    )
    try:
        pdf = await render_pdf(doc, request.is_disconnected)
    except ClientGoneError:
        # nobody is listening, the status only shows in logs
        return Response(status_code=499)
    except RenderError:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Could not build the PDF, check your dates and links",
        )
    return Response(content=pdf, media_type="application/pdf")
