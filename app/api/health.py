from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database.connection import get_db

router = APIRouter()


@router.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "application": "TalentSync AI",
        "message": "API is running successfully",
    }


@router.get("/database")
def database_health(db: Annotated[Session, Depends(get_db)]):

    try:
        db.execute(text("SELECT 1"))

        return {
            "status": "connected",
            "database": "PostgreSQL",
            "application": "TalentSync AI",
        }

    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database connection failed")
