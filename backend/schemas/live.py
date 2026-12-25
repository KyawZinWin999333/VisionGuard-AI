from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

LiveStatus = Literal[
    "idle", "starting", "running", "stopping",
    "completed", "failed", "interrupted",
]

class LiveStart(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_type: Literal["webcam", "video"] = "webcam"
    camera_index: int = Field(default=0, ge=0, le=3)
    video_name: str | None = Field(default=None, max_length=255)
    inference_size: Literal[640, 960] = 960
    max_frames: int = Field(default=3000, ge=1, le=18000)
    max_duration_seconds: int = Field(default=300, ge=1, le=900)


class LiveWorker(BaseModel):
    track_id: int
    track_generation: int
    helmet_evidence: str
    helmet_status: str
    vest_evidence: str
    vest_status: str


class LiveState(BaseModel):
    session_id: str | None = None
    status: LiveStatus
    source_type: Literal["webcam", "video"] | None = None
    source_label: str | None = None
    inference_size: int | None = None
    max_frames: int | None = None
    max_duration_seconds: int | None = None
    time_basis: Literal["media", "monotonic"] | None = None
    frames_processed: int = 0
    frame_sequence: int = 0
    elapsed_seconds: float = 0.0
    pipeline_fps: float | None = None
    current_workers: int = 0
    worker_frame_observations: int = 0
    active_incidents: int = 0
    incidents_total: int = 0
    workers: list[LiveWorker] = Field(default_factory=list)
    recent_incidents: list[dict] = Field(default_factory=list)
    persistence_state: Literal[
        "not_started", "running", "persisted", "failed_or_unconfirmed"
    ] = "not_started"
    end_reason: str | None = None
    message: str | None = None


class LiveSources(BaseModel):
    supported_camera_indices: list[int]
    videos: list[str]
