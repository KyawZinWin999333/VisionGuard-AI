from datetime import date

from pydantic import BaseModel


class AnalyticsSummary(BaseModel):

    sessions_total: int
    sessions_by_status: dict[str, int]

    incidents_total: int
    incidents_by_status: dict[str, int]
    incidents_by_review: dict[str, int]
    incidents_by_category: dict[str, int]

    recovered_incidents: int

    frames_processed: int
    worker_frame_observations: int
    unique_track_generations_total: int

    aggregate_pipeline_fps: float | None
    timed_sessions: int

    observation_counts: dict[str, dict[str, int]]


class TrendPoint(BaseModel):

    date_utc: date
    helmet: int
    vest: int
    total: int


class TrendResponse(BaseModel):

    days: int
    time_basis: str
    items: list[TrendPoint]


class CategoryPoint(BaseModel):

    category: str
    active: int
    closed: int
    total: int


class CategoryDistribution(BaseModel):

    items: list[CategoryPoint]