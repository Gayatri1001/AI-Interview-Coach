
import hashlib
import secrets

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models.candidate import Candidate
from app.models.candidate_invitation import CandidateInvitation
from app.models.user import User

from app.repositories.invitation_repository import (
    create_invitation,
    get_invitation_by_hash,
    revoke_invitation,
)


def create_candidate_invitation(
    db: Session,
    *,
    candidate_id: int,
    recruiter_id: int,
):
    # Verify that this candidate belongs to the recruiter.
    candidate = (
        db.query(Candidate)
        .filter(
            Candidate.id == candidate_id,
            Candidate.owner_id == recruiter_id,
        )
        .first()
    )

    if candidate is None:
        return None, "candidate_not_found"

    if candidate.user_id is not None:
        return None, "profile_already_linked"

    # Generate a cryptographically secure random token.
    raw_token = secrets.token_urlsafe(32)

    # Store only the SHA-256 hash.
    token_hash = hashlib.sha256(
        raw_token.encode("utf-8")
    ).hexdigest()

    expires_at = datetime.now(timezone.utc) + timedelta(hours=24)

    invitation = create_invitation(
        db,
        candidate_id=candidate.id,
        recruiter_id=recruiter_id,
        token_hash=token_hash,
        expires_at=expires_at,
    )

    return {
        "invitation_id": invitation.id,
        "candidate_email": candidate.email,
        "token": raw_token,
        "expires_at": invitation.expires_at,
    }, None


def accept_candidate_invitation(
    db: Session,
    *,
    raw_token: str,
    candidate_user_id: int,
):
    if not raw_token or len(raw_token) > 200:
        return None, "invalid_invitation"

    token_hash = hashlib.sha256(
        raw_token.encode("utf-8")
    ).hexdigest()

    # Lock invitation during acceptance to prevent token reuse.
    invitation = get_invitation_by_hash(
        db,
        token_hash,
        lock=True,
    )

    if invitation is None:
        return None, "invalid_invitation"

    if invitation.used_at is not None:
        return None, "invitation_already_used"

    now = datetime.now(timezone.utc)
    expiry = invitation.expires_at

    # SQLite may return a naive datetime in tests.
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    if expiry <= now:
        return None, "invitation_expired"

    user = (
        db.query(User)
        .filter(User.id == candidate_user_id)
        .with_for_update()
        .first()
    )

    if user is None or user.role != "candidate":
        return None, "invalid_user_role"

    if not user.is_active:
        return None, "candidate_account_inactive"

    candidate = (
        db.query(Candidate)
        .filter(Candidate.id == invitation.candidate_id)
        .with_for_update()
        .first()
    )

    if candidate is None:
        return None, "candidate_not_found"

    # Ensure the profile is still managed by the inviting recruiter.
    if candidate.owner_id != invitation.recruiter_id:
        return None, "invitation_no_longer_valid"

    # Verify the authenticated candidate account matches
    # the email address to which the invitation was addressed.
    if candidate.email.strip().lower() != user.email.strip().lower():
        return None, "email_mismatch"

    if candidate.user_id is not None:
        return None, "profile_already_linked"

    # Ensure one candidate account cannot link to multiple profiles.
    existing_profile = (
        db.query(Candidate)
        .filter(Candidate.user_id == user.id)
        .first()
    )

    if existing_profile is not None:
        return None, "account_already_linked"

    # Link the account and consume the invitation atomically.
    candidate.user_id = user.id
    invitation.used_at = now

    try:
        db.commit()
        db.refresh(candidate)
    except Exception:
        db.rollback()
        raise

    return {
        "candidate_id": candidate.id,
        "user_id": user.id,
        "message": "Candidate account linked successfully.",
    }, None

def revoke_candidate_invitation(
    db: Session,
    invitation_id: int,
    *,
    recruiter_id: int,
):
    return revoke_invitation(
        db,
        invitation_id,
        recruiter_id=recruiter_id,
    )