
from sqlalchemy import Column, Integer, String, Text, ForeignKey, DateTime, func
from app.database.base import Base


class InterviewQuestion(Base):
    __tablename__ = "interview_questions"

    id = Column(Integer, primary_key=True, index=True)

    session_id = Column(
        Integer,
        ForeignKey("interview_sessions.id"),
        nullable=False,
    )

    question = Column(Text, nullable=False)
    candidate_answer = Column(Text, nullable=True)
    evaluation = Column(Text, nullable=True)
    score = Column(Integer, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
