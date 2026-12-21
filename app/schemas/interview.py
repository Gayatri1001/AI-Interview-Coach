
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator


class Candidate(BaseModel):
    name: str = Field(
        ...,
        min_length=3,
        max_length=50,
        description="Candidate full name",
    )

    email: EmailStr

    experience: int = Field(
        ...,
        ge=0,
        le=40,
        description="Years of experience",
    )

    skills: list[str] = Field(
        ...,
        min_length=1,
        description="Technical skills",
    )


class CandidateCreate(BaseModel):
    name: str = Field(
        ...,
        min_length=3,
        max_length=50,
        description="Candidate full name",
    )

    email: EmailStr

    experience: int = Field(
        default=0,
        ge=0,
        le=40,
        description="Years of experience",
    )


class CandidateResponse(BaseModel):
    id: int
    message: str
    candidate: Candidate


class AnswerEvaluationRequest(BaseModel):
    skill: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Technical skill being evaluated",
    )

    question: str = Field(
        ...,
        min_length=5,
        max_length=1000,
        description="Interview question",
    )

    candidate_answer: str = Field(
        ...,
        min_length=10,
        max_length=5000,
        description="Candidate's answer",
    )

    @field_validator("candidate_answer")
    @classmethod
    def validate_candidate_answer(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Candidate answer cannot be empty")

        return value


class InterviewSessionCreate(BaseModel):
    candidate_id: int = Field(
        ...,
        gt=0,
        description="Candidate ID",
    )

    skill: str = Field(
        ...,
        min_length=1,
        max_length=50,
    )

    difficulty: Literal[
        "beginner",
        "intermediate",
        "advanced",
    ] = "beginner"


class SubmitAnswerRequest(BaseModel):
    candidate_answer: str = Field(
        ...,
        min_length=10,
        max_length=5000,
        description="Candidate's interview answer",
    )

    @field_validator("candidate_answer")
    @classmethod
    def validate_candidate_answer(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Candidate answer cannot be empty")

        return value
