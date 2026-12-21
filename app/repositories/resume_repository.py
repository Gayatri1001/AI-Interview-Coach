
from sqlalchemy.orm import Session

from app.models.resume import Resume


def create_resume(
    db: Session,
    candidate_id: int,
    file_name: str,
    file_path: str,
    content_type: str,
    file_size: int,
    extracted_text: str,
):
    resume = Resume(
        candidate_id=candidate_id,
        file_name=file_name,
        file_path=file_path,
        content_type=content_type,
        file_size=file_size,
        extracted_text=extracted_text,
    )

    db.add(resume)
    db.commit()
    db.refresh(resume)

    return resume


def get_resume_by_id(
    db: Session,
    resume_id: int,
    candidate_id: int,
):
    return (
        db.query(Resume)
        .filter(
            Resume.id == resume_id,
            Resume.candidate_id == candidate_id,
        )
        .first()
    )


def get_resume_analysis(
    db: Session,
    resume_id: int,
    candidate_id: int,
):
    return (
        db.query(Resume.analysis)
        .filter(
            Resume.id == resume_id,
            Resume.candidate_id == candidate_id,
        )
        .scalar()
    )


def get_resumes_by_candidate_id(
    db: Session,
    candidate_id: int,
):
    return (
        db.query(Resume)
        .filter(Resume.candidate_id == candidate_id)
        .order_by(Resume.created_at.desc())
        .all()
    )
