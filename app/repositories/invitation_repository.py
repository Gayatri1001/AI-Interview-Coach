
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.candidate_invitation import CandidateInvitation


def create_invitation(
    db: Session,
    *,
    candidate_id: int,
    recruiter_id: int,
    token_hash: str,
    expires_at: datetime,
):
    invitation = CandidateInvitation(
        candidate_id=candidate_id,
        recruiter_id=recruiter_id,
        token_hash=token_hash,
        expires_at=expires_at,
    )

    db.add(invitation)

    try:
        db.commit()
        db.refresh(invitation)
    except Exception:
        db.rollback()
        raise

    return invitation


def get_invitation_by_hash(
    db: Session,
    token_hash: str,
    *,
    lock: bool = False,
):
    query = db.query(CandidateInvitation).filter(
        CandidateInvitation.token_hash == token_hash
    )

    if lock:
        query = query.with_for_update()

    return query.first()


def revoke_invitation(
    db: Session,
    invitation_id: int,
    *,
    recruiter_id: int,
):
    query = db.query(CandidateInvitation).filter(
        CandidateInvitation.id == invitation_id,
        CandidateInvitation.recruiter_id == recruiter_id,
        CandidateInvitation.used_at.is_(None),
    )

    invitation = query.with_for_update().first()

    if invitation is None:
        return None

    invitation.used_at = datetime.now(timezone.utc)

    try:
        db.commit()
        db.refresh(invitation)
    except Exception:
        db.rollback()
        raise

    return invitation
