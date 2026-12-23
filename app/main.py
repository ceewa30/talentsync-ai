from fastapi import FastAPI

from app.core.config import settings
from app.api.health import router as health_router
from app.api.resumes import router as resume_router
from app.api.jobs import router as job_router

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
