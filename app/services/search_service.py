from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.embeddings import EMBEDDING_VERSION
from app.models.job import Job
from app.schemas.search import JobSearchResult


def search_jobs_by_vector(
    db: Session,
    vector: list[float],
    limit: int = 10,
    *,
    owner_id: UUID,
) -> list[JobSearchResult]:

    distance = Job.embedding.cosine_distance(vector)

    statement = (
        select(
            Job.id,
            Job.title,
            Job.company,
            Job.location,
            distance.label("cosine_distance"),
        )
        .where(
            Job.owner_id == owner_id,
            Job.embedding.is_not(None),
            Job.embedding_version == EMBEDDING_VERSION,
        )
        .order_by(distance.asc())
        .limit(limit)
    )

    rows = db.execute(statement).all()

    return [
        JobSearchResult(
            job_id=row.id,
            title=row.title,
            company=row.company,
            location=row.location,
            cosine_similarity=round(
                max(
                    -1.0,
                    min(1.0, 1.0 - row.cosine_distance),
                ),
                4,
            ),
        )
        for row in rows
    ]
