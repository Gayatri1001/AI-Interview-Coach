from sqlalchemy.orm import Session

from app.repositories.candidate_repository import (
    create_candidate as save_candidate,
    get_candidates,
    get_candidate_by_id,
    update_candidate as edit_candidate,
    delete_candidate as remove_candidate,
    get_candidates_paginated,
    search_candidates_by_experience,
    filter_candidates_by_experience,
    sort_candidates_by_experience,
    link_candidate_user,
    get_candidate_by_user_id,
)


def create_candidate(
    db: Session,
    name: str,
    email: str,
    experience: int,
    *,
    owner_id: int,
):
    return save_candidate(
        db, name, email, experience, owner_id=owner_id
    )


def list_candidates(db: Session, *, owner_id: int):
    return get_candidates(db, owner_id=owner_id)


def find_candidate(
    db: Session,
    candidate_id: int,
    *,
    owner_id: int,
):
    return get_candidate_by_id(
        db, candidate_id, owner_id=owner_id
    )


def update_candidate(
    db: Session,
    candidate_id: int,
    name: str,
    email: str,
    experience: int,
    *,
    owner_id: int,
):
    return edit_candidate(
        db,
        candidate_id,
        name,
        email,
        experience,
        owner_id=owner_id,
    )


def delete_candidate(
    db: Session,
    candidate_id: int,
    *,
    owner_id: int,
):
    return remove_candidate(
        db, candidate_id, owner_id=owner_id
    )


def search_candidates(
    db: Session,
    min_experience: int,
    *,
    owner_id: int,
):
    return search_candidates_by_experience(
        db, min_experience, owner_id=owner_id
    )


def filter_candidates(
    db: Session,
    min_experience: int,
    max_experience: int,
    *,
    owner_id: int,
):
    return filter_candidates_by_experience(
        db,
        min_experience,
        max_experience,
        owner_id=owner_id,
    )


def sort_candidates(
    db: Session,
    descending: bool = False,
    *,
    owner_id: int,
):
    return sort_candidates_by_experience(
        db, descending, owner_id=owner_id
    )


def paginate_candidates(
    db: Session,
    skip: int = 0,
    limit: int = 10,
    *,
    owner_id: int,
):
    return get_candidates_paginated(
        db, skip, limit, owner_id=owner_id
    )

def link_candidate_account(
    db: Session,
    candidate_id: int,
    *,
    owner_id: int,
):
    return link_candidate_user(
        db,
        candidate_id,
        owner_id=owner_id,
    )

def find_candidate_by_user_id(
    db: Session,
    user_id: int,
):
    return get_candidate_by_user_id(
        db,
        user_id,
    )