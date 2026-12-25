from math import isfinite

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models import (
    MonitoringSession,
    IncidentRecord,
    SessionStatistics,
    utc_now,
)


class MonitoringRepository:

    def __init__(self, db: Session):
        self.db = db

    def get_session(
        self,
        session_id: str,
    ) -> MonitoringSession:

        record = self.db.get(
            MonitoringSession,
            session_id,
        )

        if record is None:
            raise LookupError("Monitoring session not found")

        return record

    def create_session(
        self,
        *,
        session_id: str,
        source_type: str,
        source_label: str,
        model_file: str,
        inference_size: int,
        time_basis: str,
        config_snapshot: dict,
    ) -> MonitoringSession:

        if not session_id.strip() or len(session_id) > 64:
            raise ValueError("Invalid session ID")

        for value in (source_label, model_file):
            if not value.strip() or len(value) > 255:
                raise ValueError("Invalid session metadata")

        if self.db.get(MonitoringSession, session_id):
            raise ValueError("Session ID already exists")

        record = MonitoringSession(
            session_id=session_id,
            source_type=source_type,
            source_label=source_label,
            model_file=model_file,
            inference_size=inference_size,
            time_basis=time_basis,
            config_snapshot=dict(config_snapshot),
            status="created",
        )

        self.db.add(record)
        self.db.flush()

        return record

    def start_session(
        self,
        session_id: str,
    ) -> MonitoringSession:

        record = self.get_session(session_id)

        if record.status != "created":
            raise ValueError("Session cannot be started")

        record.status = "running"
        record.started_at_utc = utc_now()

        self.db.flush()

        return record

    def record_observation_time(
        self,
        session_id: str,
        first_timestamp: float,
        last_timestamp: float,
    ) -> None:

        record = self.get_session(session_id)

        if record.status != "running":
            raise ValueError("Session is not running")

        if (
            not isfinite(first_timestamp)
            or not isfinite(last_timestamp)
            or first_timestamp < 0
            or last_timestamp < first_timestamp
        ):
            raise ValueError("Invalid observation timestamps")

        if record.first_observation_at is None:
            record.first_observation_at = first_timestamp

        elif record.first_observation_at != first_timestamp:
            raise ValueError("First observation cannot change")

        if (
            record.last_observation_at is not None
            and last_timestamp < record.last_observation_at
        ):
            raise ValueError("Observation time cannot go backwards")

        record.last_observation_at = last_timestamp

    def save_statistics(
        self,
        session_id: str,
        summary: dict,
    ) -> SessionStatistics:

        monitoring = self.get_session(session_id)

        if summary.get("session_id") != session_id:
            raise ValueError("Statistics session ID mismatch")

        if summary.get("time_basis") != monitoring.time_basis:
            raise ValueError("Statistics time basis mismatch")

        fields = (
            "frames_processed",
            "unique_tracking_ids",
            "unique_track_generations",
            "worker_frame_observations",
            "peak_active_incidents",
        )

        for field in fields:
            value = summary[field]

            if type(value) is not int or value < 0:
                raise ValueError(
                    f"Invalid statistics field: {field}"
                )

        processing_seconds = summary.get(
            "processing_seconds",
            summary.get("monitoring_seconds"),
        )

        pipeline_fps = summary.get("pipeline_fps")

        for value in (processing_seconds, pipeline_fps):
            if value is not None and (
                not isfinite(value) or value < 0
            ):
                raise ValueError("Invalid performance statistics")

        record = self.db.get(
            SessionStatistics,
            session_id,
        )

        if record is None:
            record = SessionStatistics(
                session_id=session_id
            )
            self.db.add(record)

        for field in fields:
            setattr(record, field, summary[field])

        record.pipeline_fps = pipeline_fps
        record.processing_seconds = processing_seconds

        # Incident rows are already stored separately.
        record.summary = {
            key: value
            for key, value in summary.items()
            if key != "incidents"
        }

        self.db.flush()

        return record

    def finish_session(
        self,
        session_id: str,
        *,
        end_reason: str,
        status: str = "completed",
    ) -> MonitoringSession:

        record = self.get_session(session_id)

        if status not in (
            "completed",
            "failed",
            "interrupted",
        ):
            raise ValueError("Invalid terminal session status")

        if not end_reason.strip() or len(end_reason) > 100:
            raise ValueError("Invalid session end reason")

        if record.status == status:
            if record.session_end_reason != end_reason:
                raise ValueError("Conflicting session termination")

            return record

        if record.status not in ("created", "running"):
            raise ValueError("Session has already ended")

        self.db.flush()

        active_incident = self.db.execute(
            select(IncidentRecord.incident_id)
            .where(
                IncidentRecord.session_id == session_id,
                IncidentRecord.status == "active",
            )
            .limit(1)
        ).scalar_one_or_none()

        if active_incident is not None:
            raise ValueError(
                "Resolve incident lifecycle before ending session"
            )

        record.status = status
        record.session_end_reason = end_reason
        record.ended_at_utc = utc_now()

        self.db.flush()

        return record