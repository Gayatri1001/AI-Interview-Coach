from sqlalchemy.orm import Session
from app.models.candidate import Candidate
from sqlalchemy import func
from app.models.user import User


def create_candidate(
    db: Session,
    name: str,
    email: str,
    experience: int,
    owner_id: int,
):
    candidate = Candidate(
        name=name,
        email=email,
        experience=experience,
        owner_id=owner_id,
    )
    db.add(candidate)
    db.commit()
    db.refresh(candidate)
    return candidate


def get_candidates(db: Session, *, owner_id: int):
    return (
        db.query(Candidate)
        .filter(Candidate.owner_id == owner_id)
        .all()
    )


def get_candidate_by_id(
    db: Session,
    candidate_id: int,
    *,
    owner_id: int,
):
    return (
        db.query(Candidate)
        .filter(
            Candidate.id == candidate_id,
            Candidate.owner_id == owner_id,
        )
        .first()
    )

def get_candidate_by_user_id(
    db: Session,
    user_id: int,
):
    return (
        db.query(Candidate)
        .filter(Candidate.user_id == user_id)
        .first()
    )


def delete_candidate(
    db: Session,
    candidate_id: int,
    *,
    owner_id: int,
):
    candidate = get_candidate_by_id(
        db, candidate_id, owner_id=owner_id
    )

    if candidate is None:
        return None

    db.delete(candidate)
    db.commit()
    return candidate


def update_candidate(
    db: Session,
    candidate_id: int,
    name: str,
    email: str,
    experience: int,
    *,
    owner_id: int,
):
    candidate = get_candidate_by_id(
        db, candidate_id, owner_id=owner_id
    )

    if candidate is None:
        return None

    candidate.name = name
    candidate.email = email
    candidate.experience = experience

    db.commit()
    db.refresh(candidate)
    return candidate


def get_candidates_paginated(
    db: Session,
    skip: int = 0,
    limit: int = 10,
    *,
    owner_id: int,
):
    return (
        db.query(Candidate)
        .filter(Candidate.owner_id == owner_id)
        .order_by(Candidate.id.asc())
        .offset(skip)
        .limit(limit)
        .all()
    )


def search_candidates_by_experience(
    db: Session,
    min_experience: int,
    *,
    owner_id: int,
):
    return (
        db.query(Candidate)
        .filter(
            Candidate.owner_id == owner_id,
            Candidate.experience >= min_experience,
        )
        .all()
    )


def filter_candidates_by_experience(
    db: Session,
    min_experience: int,
    max_experience: int,
    *,
    owner_id: int,
):
    return (
        db.query(Candidate)
        .filter(
            Candidate.owner_id == owner_id,
            Candidate.experience >= min_experience,
            Candidate.experience <= max_experience,
        )
        .all()
    )


def sort_candidates_by_experience(
    db: Session,
    descending: bool = False,
    *,
    owner_id: int,
):
    query = db.query(Candidate).filter(
        Candidate.owner_id == owner_id
    )

    if descending:
        return query.order_by(Candidate.experience.desc()).all()

    return query.order_by(Candidate.experience.asc()).all()


def link_candidate_user(
    db: Session,
    candidate_id: int,
    *,
    owner_id: int,
):
    # Find the candidate profile owned by this recruiter.
    candidate = (
        db.query(Candidate)
        .filter(
            Candidate.id == candidate_id,
            Candidate.owner_id == owner_id,
        )
        .first()
    )

    if candidate is None:
        return None, "candidate_not_found"

    # Find a candidate login account with the same email.
    user = (
        db.query(User)
        .filter(
            func.lower(User.email)
            == func.lower(candidate.email)
        )
        .first()
    )

    if user is None:
        return None, "candidate_account_not_found"

    if user.role != "candidate":
        return None, "invalid_user_role"

    if not user.is_active:
        return None, "candidate_account_inactive"

    if candidate.user_id == user.id:
        return candidate, "already_linked"

    if candidate.user_id is not None:
        return None, "profile_already_linked"

    existing_profile = (
        db.query(Candidate)
        .filter(Candidate.user_id == user.id)
        .first()
    )

    if existing_profile is not None:
        return None, "account_already_linked"

    candidate.user_id = user.id

    try:
        db.commit()
        db.refresh(candidate)
    except Exception:
        db.rollback()
        raise

    return candidate, None
