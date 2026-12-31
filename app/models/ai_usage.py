from datetime import date
from uuid import UUID

from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class AIUsageDaily(Base):
    __tablename__ = "ai_usage_daily"
    __table_args__ = (
        CheckConstraint("request_count >= 0", name="ck_ai_usage_daily_count"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    usage_date: Mapped[date] = mapped_column(Date, primary_key=True)

    request_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
