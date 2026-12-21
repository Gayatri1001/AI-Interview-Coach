
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, func

from app.database.base import Base


class InterviewSession(Base):
    __tablename__ = "interview_sessions"

    id = Column(Integer, primary_key=True, index=True)

    candidate_id = Column(
        Integer,
        ForeignKey("candidates.id"),
        nullable=False,
    )

    skill = Column(String(50), nullable=False)
    difficulty = Column(String(20), nullable=False, default="beginner")
    status = Column(String(20), nullable=False, default="in_progress")

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
