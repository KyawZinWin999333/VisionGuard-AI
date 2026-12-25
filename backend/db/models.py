from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

from backend.db.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return uuid4().hex


class UTCDateTime(TypeDecorator):
    """
    Normalize database timestamps to UTC.

    SQLite returns naive datetime objects.
    Restore their UTC timezone when reading records.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timezone-aware datetime required")

        return value.astimezone(timezone.utc)

    def process_result_value(self, value, dialect):
        if value is None:
            return None

        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)

        return value.astimezone(timezone.utc)


# ==========================================
# 1. MONITORING SESSIONS
# ==========================================

class MonitoringSession(Base):
    __tablename__ = "monitoring_sessions"

    session_id: Mapped[str] = mapped_column(
        String(64), primary_key=True, default=new_id
    )

    source_type: Mapped[str] = mapped_column(String(20))
    source_label: Mapped[str] = mapped_column(String(255))

    model_file: Mapped[str] = mapped_column(String(255))
    inference_size: Mapped[int] = mapped_column(Integer)

    time_basis: Mapped[str] = mapped_column(String(20))

    status: Mapped[str] = mapped_column(
        String(20), default="created"
    )

    config_snapshot: Mapped[dict] = mapped_column(
        JSON, default=dict
    )

    created_at_utc: Mapped[datetime] = mapped_column(
        UTCDateTime(), default=utc_now
    )

    started_at_utc: Mapped[datetime | None] = mapped_column(
        UTCDateTime(), nullable=True
    )

    ended_at_utc: Mapped[datetime | None] = mapped_column(
        UTCDateTime(), nullable=True
    )

    first_observation_at: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )

    last_observation_at: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )

    session_end_reason: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    __table_args__ = (
        UniqueConstraint(
            "session_id",
            "time_basis",
            name="uq_session_time_basis",
        ),
        CheckConstraint(
            "source_type IN ('video', 'webcam')",
            name="ck_session_source_type",
        ),
        CheckConstraint(
            "(source_type = 'video' AND time_basis = 'media') OR "
            "(source_type = 'webcam' AND time_basis = 'monotonic')",
            name="ck_session_time_basis",
        ),
        CheckConstraint(
            "inference_size IN (640, 960)",
            name="ck_session_inference_size",
        ),
        CheckConstraint(
            "status IN "
            "('created', 'running', 'completed', "
            "'failed', 'interrupted')",
            name="ck_session_status",
        ),
        CheckConstraint(
            "(status = 'created' "
            "AND started_at_utc IS NULL "
            "AND ended_at_utc IS NULL) OR "
            "(status = 'running' "
            "AND started_at_utc IS NOT NULL "
            "AND ended_at_utc IS NULL) OR "
            "(status IN ('completed', 'failed', 'interrupted') "
            "AND ended_at_utc IS NOT NULL "
            "AND session_end_reason IS NOT NULL)",
            name="ck_session_lifecycle",
        ),
        CheckConstraint(
            "ended_at_utc IS NULL OR "
            "started_at_utc IS NULL OR "
            "ended_at_utc >= started_at_utc",
            name="ck_session_utc_order",
        ),
        CheckConstraint(
            "first_observation_at IS NULL OR "
            "first_observation_at >= 0",
            name="ck_session_first_observation",
        ),
        CheckConstraint(
            "last_observation_at IS NULL OR "
            "(first_observation_at IS NOT NULL AND "
            "last_observation_at >= first_observation_at)",
            name="ck_session_observation_order",
        ),
        Index("ix_sessions_status", "status"),
        Index("ix_sessions_created_at", "created_at_utc"),
    )


# ==========================================
# 2. INCIDENTS
# ==========================================

class IncidentRecord(Base):
    __tablename__ = "incidents"

    incident_id: Mapped[str] = mapped_column(
        String(128), primary_key=True
    )

    session_id: Mapped[str] = mapped_column(String(64))

    track_id: Mapped[int] = mapped_column(Integer)
    track_generation: Mapped[int] = mapped_column(Integer)

    category: Mapped[str] = mapped_column(String(20))
    time_basis: Mapped[str] = mapped_column(String(20))

    first_missing_at: Mapped[float] = mapped_column(Float)
    confirmed_at: Mapped[float] = mapped_column(Float)

    status: Mapped[str] = mapped_column(
        String(20), default="active"
    )

    closed_at: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )

    closure_reason: Mapped[str | None] = mapped_column(
        String(30), nullable=True
    )

    notification_suppressed: Mapped[bool] = mapped_column(
        Boolean, default=False
    )

    review_status: Mapped[str] = mapped_column(
        String(20), default="pending"
    )

    review_notes: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    reviewed_at_utc: Mapped[datetime | None] = mapped_column(
        UTCDateTime(), nullable=True
    )

    recorded_at_utc: Mapped[datetime] = mapped_column(
        UTCDateTime(), default=utc_now
    )

    updated_at_utc: Mapped[datetime] = mapped_column(
        UTCDateTime(), default=utc_now, onupdate=utc_now
    )

    @property
    def recovered(self) -> bool:
        return (
            self.status == "closed"
            and self.closure_reason == "recovered"
        )

    @property
    def confirmation_duration_seconds(self) -> float:
        return self.confirmed_at - self.first_missing_at

    @property
    def active_duration_seconds(self) -> float | None:
        if self.closed_at is None:
            return None

        return self.closed_at - self.confirmed_at

    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "time_basis"],
            [
                "monitoring_sessions.session_id",
                "monitoring_sessions.time_basis",
            ],
            name="fk_incident_monitoring_session",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "track_id >= 0 AND track_generation >= 1",
            name="ck_incident_tracking",
        ),
        CheckConstraint(
            "category IN ('helmet', 'vest')",
            name="ck_incident_category",
        ),
        CheckConstraint(
            "first_missing_at >= 0 AND "
            "confirmed_at >= first_missing_at",
            name="ck_incident_timestamp_order",
        ),
        CheckConstraint(
            "(status = 'active' AND closed_at IS NULL "
            "AND closure_reason IS NULL) OR "
            "(status = 'closed' AND closed_at IS NOT NULL "
            "AND closed_at >= confirmed_at "
            "AND closure_reason IS NOT NULL "
            "AND closure_reason IN "
            "('recovered', 'track_lost', 'session_ended'))",
            name="ck_incident_lifecycle",
        ),
        CheckConstraint(
            "(review_status = 'pending' "
            "AND reviewed_at_utc IS NULL) OR "
            "(review_status IN ('confirmed', 'dismissed') "
            "AND reviewed_at_utc IS NOT NULL)",
            name="ck_incident_review",
        ),
        Index(
            "ix_incidents_session_status",
            "session_id",
            "status",
        ),
        Index(
            "ix_incidents_category_status",
            "category",
            "status",
        ),
        Index(
            "ix_incidents_recorded_at",
            "recorded_at_utc",
        ),
        Index(
            "ix_incidents_review_status",
            "review_status",
        ),
    )


# ==========================================
# 3. SESSION STATISTICS
# ==========================================

class SessionStatistics(Base):
    __tablename__ = "session_statistics"

    session_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(
            "monitoring_sessions.session_id",
            ondelete="CASCADE",
        ),
        primary_key=True,
    )

    frames_processed: Mapped[int] = mapped_column(
        Integer, default=0
    )

    unique_tracking_ids: Mapped[int] = mapped_column(
        Integer, default=0
    )

    unique_track_generations: Mapped[int] = mapped_column(
        Integer, default=0
    )

    worker_frame_observations: Mapped[int] = mapped_column(
        Integer, default=0
    )

    pipeline_fps: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )

    processing_seconds: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )

    peak_active_incidents: Mapped[int] = mapped_column(
        Integer, default=0
    )

    summary: Mapped[dict] = mapped_column(
        JSON, default=dict
    )

    updated_at_utc: Mapped[datetime] = mapped_column(
        UTCDateTime(), default=utc_now, onupdate=utc_now
    )

    __table_args__ = (
        CheckConstraint(
            "frames_processed >= 0 AND "
            "unique_tracking_ids >= 0 AND "
            "unique_track_generations >= 0 AND "
            "worker_frame_observations >= 0 AND "
            "peak_active_incidents >= 0",
            name="ck_statistics_counts",
        ),
        CheckConstraint(
            "pipeline_fps IS NULL OR pipeline_fps >= 0",
            name="ck_statistics_fps",
        ),
        CheckConstraint(
            "processing_seconds IS NULL OR "
            "processing_seconds >= 0",
            name="ck_statistics_processing_time",
        ),
    )


# ==========================================
# 4. INCIDENT EVIDENCE
# ==========================================

class IncidentEvidence(Base):
    __tablename__ = "incident_evidence"

    evidence_id: Mapped[str] = mapped_column(
        String(64), primary_key=True, default=new_id
    )

    incident_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey(
            "incidents.incident_id",
            ondelete="CASCADE",
        ),
        index=True,
    )

    evidence_type: Mapped[str] = mapped_column(String(20))
    storage_key: Mapped[str] = mapped_column(
        String(512), unique=True
    )

    content_type: Mapped[str] = mapped_column(String(100))

    observation_at: Mapped[float | None] = mapped_column(
        Float, nullable=True
    )

    size_bytes: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )

    sha256: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )

    created_at_utc: Mapped[datetime] = mapped_column(
        UTCDateTime(), default=utc_now
    )

    __table_args__ = (
        CheckConstraint(
            "evidence_type IN ('image', 'video')",
            name="ck_evidence_type",
        ),
        CheckConstraint(
            "observation_at IS NULL OR observation_at >= 0",
            name="ck_evidence_observation",
        ),
        CheckConstraint(
            "size_bytes IS NULL OR size_bytes >= 0",
            name="ck_evidence_size",
        ),
    )