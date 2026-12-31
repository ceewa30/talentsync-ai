import logging
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.ai_usage import AIUsageDaily
from app.models.user import User
from app.security.metrics import record_quota_outcome
from app.security.settings import SecuritySettings

logger = logging.getLogger(__name__)


def reserve_ai_request(db: Session, user: User, config: SecuritySettings) -> int:
    """Count an attempted paid operation atomically, even if the AI call fails."""
    today = datetime.now(UTC).date()

    statement = (
        insert(AIUsageDaily)
        .values(user_id=user.id, usage_date=today, request_count=1)
        .on_conflict_do_update(
            index_elements=[AIUsageDaily.user_id, AIUsageDaily.usage_date],
            set_={
                "request_count": AIUsageDaily.request_count + 1,
            },
            where=(AIUsageDaily.request_count < config.AI_DAILY_REQUEST_LIMIT),
        )
        .returning(AIUsageDaily.request_count)
    )
    # An independent transaction preserves reservations if the caller rolls back.
    try:
        bind = db.get_bind()

        engine = bind.engine if isinstance(bind, Connection) else bind

        # Commit the quota independently of the business transaction.
        with Session(bind=engine) as quota_db, quota_db.begin():
            count = quota_db.scalar(statement)

    except SQLAlchemyError as exc:
        record_quota_outcome("unavailable")

        logger.error("AI quota service unavailable.")

        raise HTTPException(
            status_code=503,
            detail="AI quota service is temporarily unavailable.",
        ) from exc

    if count is None:
        record_quota_outcome("denied")

        logger.warning("AI daily quota exceeded.")

        raise HTTPException(
            status_code=429,
            detail="Daily AI request limit reached.",
        )
    record_quota_outcome("granted")

    logger.info("AI request quota reserved.")

    return count
