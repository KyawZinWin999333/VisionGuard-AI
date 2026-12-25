from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


SessionStatus = Literal[
    "created",
    "running",
    "completed",
    "failed",
    "interrupted",
]

SourceType = Literal["video", "webcam"]


class SessionCreate(BaseModel):

    source_type: SourceType

    source_label: str = Field(
        min_length=1,
        max_length=255,
    )

    inference_size: Literal[640, 960] | None = None

    @field_validator("source_label")
    @classmethod
    def validate_source_label(cls, value: str):

        value = value.strip()

        if (
            not value
            or value in (".", "..")
            or "/" in value
            or "\\" in value
            or any(ord(char) < 32 for char in value)
        ):
            raise ValueError(
                "Provide a source label, not a filesystem path"
            )

        return value


class SessionRead(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    session_id: str
    source_type: SourceType
    source_label: str
    model_file: str
    inference_size: int
    time_basis: str
    status: SessionStatus
    config_snapshot: dict

    created_at_utc: datetime
    started_at_utc: datetime | None
    ended_at_utc: datetime | None

    first_observation_at: float | None
    last_observation_at: float | None
    session_end_reason: str | None


class SessionStatisticsRead(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    session_id: str
    frames_processed: int
    unique_tracking_ids: int
    unique_track_generations: int
    worker_frame_observations: int
    pipeline_fps: float | None
    processing_seconds: float | None
    peak_active_incidents: int
    summary: dict
    updated_at_utc: datetime


class SessionDetail(BaseModel):

    session: SessionRead
    statistics: SessionStatisticsRead | None
    incident_count: int


class SessionPage(BaseModel):

    total: int
    limit: int
    offset: int
    items: list[SessionRead]