"""AI usage per municipal day (ADR-40): enforces the daily caps and shows staff what AI costs.

Aggregate counts only. No prompt, answer, visitor text or identifier is stored.
"""

from datetime import date

from sqlalchemy import BigInteger, CheckConstraint, Date, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class AIUsageDaily(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ai_usage_daily"
    __table_args__ = (
        UniqueConstraint("day", "task", "provider", "model"),
        CheckConstraint(
            "requests >= 0 AND failures >= 0 AND failures <= requests AND input_tokens >= 0 AND output_tokens >= 0",
            name="non_negative",
        ),
    )

    day: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    task: Mapped[str] = mapped_column(String(60), nullable=False)  # prompt template name
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str] = mapped_column(String(200), nullable=False)
    requests: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    input_tokens: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")
    output_tokens: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0")
