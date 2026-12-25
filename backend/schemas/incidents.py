from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


Category = Literal["helmet", "vest"]

IncidentStatus = Literal["active", "closed"]

ReviewStatus = Literal[
    "pending",
    "confirmed",
    "dismissed",
]

ClosureReason = Literal[
    "recovered",
    "track_lost",
    "session_ended",
]


class IncidentRead(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    incident_id: str
    session_id: str

    track_id: int
    track_generation: int

    category: Category
    time_basis: str

    first_missing_at: float
    confirmed_at: float

    status: IncidentStatus

    closed_at: float | None
    closure_reason: ClosureReason | None

    recovered: bool
    confirmation_duration_seconds: float
    active_duration_seconds: float | None

    notification_suppressed: bool

    review_status: ReviewStatus
    review_notes: str | None
    reviewed_at_utc: datetime | None

    recorded_at_utc: datetime
    updated_at_utc: datetime


class IncidentPage(BaseModel):

    total: int
    limit: int
    offset: int
    items: list[IncidentRead]


class IncidentReview(BaseModel):

    model_config = ConfigDict(extra="forbid")

    review_status: ReviewStatus

    review_notes: str | None = Field(
        default=None,
        max_length=2000,
    )


class EvidenceRead(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    evidence_id: str
    evidence_type: str
    content_type: str
    observation_at: float | None
    size_bytes: int | None
    sha256: str | None
    created_at_utc: datetime


class IncidentDetail(BaseModel):

    incident: IncidentRead
    evidence: list[EvidenceRead]