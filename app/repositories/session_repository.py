
from sqlalchemy.orm import Session
from app.models.interview_session import InterviewSession


def create_session(
    db: Session,
    candidate_id: int,
    skill: str,
    difficulty: str,
):
    session = InterviewSession(
        candidate_id=candidate_id,
        skill=skill,
        difficulty=difficulty,
        status="in_progress",
    )

    db.add(session)
    db.commit()
    db.refresh(session)

    return session



def get_session_by_id(db: Session, session_id: int):
    return (
        db.query(InterviewSession)
        .filter(InterviewSession.id == session_id)
        .first()
    )


def get_sessions_by_candidate(db: Session, candidate_id: int):
    return (
        db.query(InterviewSession)
        .filter(InterviewSession.candidate_id == candidate_id)
        .order_by(InterviewSession.created_at.desc())
        .all()
    )


def update_session_status(
    db: Session,
    session_id: int,
    new_status: str,
):
    session = get_session_by_id(db, session_id)

    if not session:
        return None

    session.status = new_status
    db.commit()
    db.refresh(session)

    return session
