
from pydantic import BaseModel, Field


class CandidateInvitationAccept(BaseModel):
    token: str = Field(
        ...,
        min_length=20,
        max_length=200,
    )
