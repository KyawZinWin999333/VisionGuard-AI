from sqlalchemy.orm import Session

from backend.db.models import (
    IncidentRecord,
    MonitoringSession,
)

from visionguard.incidents import Incident


class IncidentRepository:

    IMMUTABLE_FIELDS = (
        "session_id",
        "track_id",
        "track_generation",
        "category",
        "time_basis",
        "first_missing_at",
        "confirmed_at",
        "notification_suppressed",
    )

    def __init__(self, db: Session):
        self.db = db

    def save(
        self,
        incident: Incident,
    ) -> IncidentRecord:

        if not isinstance(incident, Incident):
            raise TypeError("Expected an AI Incident object")

        payload = incident.to_dict()

        incident_id = payload["incident_id"]
        session_id = payload["session_id"]

        if (
            not incident_id.strip()
            or len(incident_id) > 128
        ):
            raise ValueError("Invalid incident ID")

        monitoring = self.db.get(
            MonitoringSession,
            session_id,
        )

        if monitoring is None:
            raise LookupError("Monitoring session not found")

        if monitoring.time_basis != payload["time_basis"]:
            raise ValueError("Incident time basis mismatch")

        record = self.db.get(
            IncidentRecord,
            incident_id,
        )

        # Never create a duplicate incident.
        if record is not None:

            for field in self.IMMUTABLE_FIELDS:
                if getattr(record, field) != payload[field]:
                    raise ValueError(
                        f"Conflicting incident field: {field}"
                    )

            # A stale active update must never reopen an incident.
            if record.status == "closed":

                if payload["status"] == "active":
                    return record

                if (
                    record.closed_at != payload["closed_at"]
                    or record.closure_reason
                    != payload["closure_reason"]
                ):
                    raise ValueError(
                        "Conflicting incident closure"
                    )

                return record

            # Repeated active record is an idempotent operation.
            if payload["status"] == "active":
                return record

            if monitoring.status != "running":
                raise ValueError("Session is not running")

            # Close the existing incident.
            record.status = "closed"
            record.closed_at = payload["closed_at"]
            record.closure_reason = payload["closure_reason"]

            self.db.flush()

            return record

        if monitoring.status != "running":
            raise ValueError("Session is not running")

        # Persist a new incident, or its latest closed snapshot.
        record = IncidentRecord(
            incident_id=incident_id,
            session_id=session_id,
            track_id=payload["track_id"],
            track_generation=payload["track_generation"],
            category=payload["category"],
            time_basis=payload["time_basis"],
            first_missing_at=payload["first_missing_at"],
            confirmed_at=payload["confirmed_at"],
            status=payload["status"],
            closed_at=payload["closed_at"],
            closure_reason=payload["closure_reason"],
            notification_suppressed=(
                payload["notification_suppressed"]
            ),
            review_status="pending",
        )

        self.db.add(record)
        self.db.flush()

        return record