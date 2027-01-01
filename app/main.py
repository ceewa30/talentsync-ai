import logging

from fastapi import FastAPI

from app.api.account import router as account_router
from app.api.auth import router as auth_router
from app.api.health import router as health_router
from app.api.jobs import router as job_router
from app.api.matches import router as match_router
from app.api.resumes import router as resume_router
from app.api.search import router as search_router
from app.core.config import settings
from app.middleware.security import SecurityHeadersMiddleware
from app.security.monitoring import install_monitoring

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)


app = FastAPI(
    title=settings.APP_NAME,
    description=("AI_powered Resume and Job Matching Platform"),
    version="1.0.0",
)

app.include_router(account_router)

app.add_middleware(SecurityHeadersMiddleware)


@app.get("/")
async def root():
    return {
        "message": "Welcome to TalentSync AI",
        "status": "running",
        "version": "1.0.0",
    }


app.include_router(auth_router)

install_monitoring(app)


app.include_router(health_router, prefix="/api/v1", tags=["Health"])

app.include_router(
    resume_router,
    prefix="/api/v1/resumes",
    tags=["Resumes"],
)

app.include_router(
    job_router,
    prefix="/api/v1/jobs",
    tags=["Jobs"],
)

app.include_router(
    match_router,
    prefix="/api/v1/matches",
    tags=["Matches"],
)

app.include_router(
    search_router, 
    prefix="/api/v1", 
    tags=["Semantic Search"]
    )
