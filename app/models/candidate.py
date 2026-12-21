
from sqlalchemy import (
    Column,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)

from app.database.base import Base


class Candidate(Base):
    __tablename__ = "candidates"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            name="uq_candidates_user_id",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(100), nullable=False)

    email = Column(
        String(100),
        unique=True,
        nullable=False,
    )

    experience = Column(Integer, default=0)

    # Recruiter who manages this candidate record
    owner_id = Column(
        Integer,
        ForeignKey(
            "users.id",
            name="fk_candidates_owner_id_users",
        ),
        nullable=True,
        index=True,
    )

    # Candidate login account linked to this profile
    user_id = Column(
        Integer,
        ForeignKey(
            "users.id",
            name="fk_candidates_user_id_users",
        ),
        nullable=True,
    )
