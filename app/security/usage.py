from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.ai_usage import AIUsageDaily
from app.models.user import User
from app.security.settings import SecuritySettings


def reserve_ai_request(db: Session, user: User, config: SecuritySettings) -> int:
    """Count an attempted paid operation atomically, even if the AI call fails."""
    today = datetime.now(UTC).date()
    stmt = (
        insert(AIUsageDaily)
        .values(user_id=user.id, usage_date=today, request_count=1)
        .on_conflict_do_update(
            index_elements=[AIUsageDaily.user_id, AIUsageDaily.usage_date],
            set_={"request_count": AIUsageDaily.request_count + 1},
            where=AIUsageDaily.request_count < config.AI_DAILY_REQUEST_LIMIT,
        )
        .returning(AIUsageDaily.request_count)
    )
    # An independent transaction preserves reservations if the caller rolls back.
    with Session(bind=db.get_bind()) as quota_db, quota_db.begin():
        count = quota_db.scalar(stmt)
    if count is None:
        raise HTTPException(status_code=429, detail="Daily AI request limit reached.")
    return count
