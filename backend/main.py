from contextlib import asynccontextmanager
from typing import Awaitable, Callable
from uuid import uuid4

import sentry_sdk
from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from langfuse import get_client as get_langfuse
from slowapi.errors import RateLimitExceeded
from sqlalchemy.exc import DBAPIError

from db import sessionmanager
from routes.ai_routes.ai import router as ai_routes
from routes.auth_routes.auth import router as auth_routes
from routes.cv_parser_routes.cv_parser import router as cv_parser_routes
from routes.profile_routes.profile import router as profile_routes
from routes.resume_routes.resume import router as resume_routes
from routes.user_input_routes.certification_routes import router as certification_routes
from routes.user_input_routes.custom_section_routes import (
    router as custom_section_routes,
)
from routes.user_input_routes.education_routes import router as education_routes
from routes.user_input_routes.experience_routes import router as experience_routes
from routes.user_input_routes.personal_info_routes import router as personal_info_routes
from routes.user_input_routes.project_routes import router as project_routes
from routes.user_input_routes.publication_routes import router as publication_routes
from routes.user_input_routes.summary_routes import router as summary_routes
from routes.user_input_routes.technical_skill_routes import (
    router as technical_skill_routes,
)
from routes.user_input_routes.user_routes import router as user_routes
from schemas.common import ErrorResponseSchema
from settings import settings
from utils.body_limit import BodyLimitMiddleware
from utils.constants import API_RATE_LIMIT
from utils.limiter import limiter
from utils.logger import RequestContextVar, get_logger, request_ctx_var
from utils.proxy_secret import ProxySecretMiddleware

logger = get_logger()

if settings.SENTRY_DSN:
    # resumes are personal data, keep bodies and ips out of sentry
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        environment=settings.ENV,
        data_collection={
            "user_info": False,
            "http_bodies": [],
            "stack_frame_variables": False,
            # prompts carry the whole CV; langfuse is where AI calls are traced
            "gen_ai": {"inputs": False, "outputs": False},
        },
        traces_sample_rate=0.1,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize db pool
    if not sessionmanager.session_factory:
        sessionmanager.init_db()

    yield
    await sessionmanager.close()
    # langfuse batches in the background, send what is left before exit
    get_langfuse().flush()


app = FastAPI(
    title="Resume-Builder",
    lifespan=lifespan,
    responses={
        status.HTTP_429_TOO_MANY_REQUESTS: {
            "model": ErrorResponseSchema,
            "description": "Rate Limit Response",
        }
    },
)

app.add_middleware(BodyLimitMiddleware)
app.add_middleware(ProxySecretMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.frontend_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.state.limiter = limiter


@app.exception_handler(DBAPIError)
async def db_error_handler(request: Request, exc: DBAPIError) -> JSONResponse:
    # 22001: a value longer than its column, the user can shorten it
    if getattr(exc.orig, "sqlstate", None) == "22001":
        return JSONResponse(
            status_code=422, content={"detail": "One of the fields is too long."}
        )
    logger.exception("Database error")
    return JSONResponse(status_code=500, content={"detail": "Internal Server Error"})


@app.exception_handler(RateLimitExceeded)
async def rate_limit_exceed_handler(request: Request, exc: RateLimitExceeded):
    response = JSONResponse(
        {"detail": "Rate limit exceeded"},
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
    )
    response = request.app.state.limiter._inject_headers(
        response, getattr(request.state, "view_rate_limit", None)
    )
    return response


@app.middleware("http")
async def logging_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    request_id = str(uuid4())
    request_path = f"{request.method} {request.url.path}"
    request_ctx_var.set(
        RequestContextVar(request_id=request_id, request_path=request_path)
    )
    extra = {}
    if settings.ENV == "local":
        extra["query"] = request.query_params  # type: ignore
    logger.info("REquest log", extra=extra)
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


app.include_router(cv_parser_routes, prefix="/api/cv_parser", tags=["CV parser"])
app.include_router(auth_routes, prefix="/api/auth", tags=["Auth"])
app.include_router(profile_routes, prefix="/api/profile", tags=["Profile"])
app.include_router(ai_routes, prefix="/api/ai", tags=["AI"])
app.include_router(resume_routes, prefix="/api/resume", tags=["Resume"])
app.include_router(user_routes, prefix="/api/users", tags=["User Management"])
app.include_router(
    personal_info_routes, prefix="/api/personal-info", tags=["Personal Info"]
)
app.include_router(summary_routes, prefix="/api/summary", tags=["Summary"])
app.include_router(education_routes, prefix="/api/education", tags=["Education"])
app.include_router(experience_routes, prefix="/api/experiences", tags=["Experience"])
app.include_router(project_routes, prefix="/api/projects", tags=["Projects"])
app.include_router(
    technical_skill_routes, prefix="/api/technical-skills", tags=["Technical Skills"]
)
app.include_router(
    publication_routes, prefix="/api/publications", tags=["Publications"]
)
app.include_router(
    certification_routes, prefix="/api/certifications", tags=["Certifications"]
)
app.include_router(
    custom_section_routes, prefix="/api/custom-sections", tags=["Custom Sections"]
)


@app.get("/healthz", tags=["Health"])
async def health() -> str:
    # unlimited, the host pings it
    return "ok"


@app.get("/", tags=["Health"])
@limiter.limit(API_RATE_LIMIT)
async def healthz(request: Request) -> str:
    return "ok!"
