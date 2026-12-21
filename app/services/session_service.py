
from sqlalchemy.orm import Session
from app.repositories.session_repository import create_session
from app.repositories.session_repository import get_session_by_id, get_sessions_by_candidate, update_session_status




def start_interview_session(
    db: Session,
    candidate_id: int,
    skill: str,
    difficulty: str,
):
    return create_session(
        db=db,
        candidate_id=candidate_id,
        skill=skill,
        difficulty=difficulty,
    )


def get_interview_session(db: Session, session_id: int):
    return get_session_by_id(db=db, session_id=session_id)


def list_candidate_sessions(db: Session, candidate_id: int):
    return get_sessions_by_candidate(
        db=db,
        candidate_id=candidate_id,
    )



def change_interview_session_status(
    db: Session,
    session_id: int,
    new_status: str,
):
    allowed_statuses = ["in_progress", "completed"]

    if new_status not in allowed_statuses:
        raise ValueError(
            "Status must be in_progress or completed"
        )

    return update_session_status(
        db=db,
        session_id=session_id,
        new_status=new_status,
    )
