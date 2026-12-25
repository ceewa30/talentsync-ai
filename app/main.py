from fastapi import FastAPI

from app.api.health import router as health_router
from app.api.jobs import router as job_router
from app.api.matches import router as match_router
from app.api.resumes import router as resume_router
from app.api.search import router as search_router
from app.core.config import settings

app = FastAPI(
    title=settings.APP_NAME,
    description=("AI_powered Resume and Job Matching Platform"),
    version="1.0.0",
)


@app.get("/")
async def root():
    return {
        "message": "Welcome to TalentSync AI",
        "status": "running",
        "version": "1.0.0",
    }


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

app.include_router(search_router, prefix="/api/v1/search", tags=["Semantic Search"])
