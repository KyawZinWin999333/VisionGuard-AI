
from dataclasses import dataclass, replace
from enum import StrEnum
from math import isfinite


class PPECategory(StrEnum):
    HELMET = "helmet"
    VEST = "vest"


class IncidentStatus(StrEnum):
    ACTIVE = "active"
    CLOSED = "closed"


class ClosureReason(StrEnum):
    RECOVERED = "recovered"
    TRACK_LOST = "track_lost"
    SESSION_ENDED = "session_ended"


class TimeBasis(StrEnum):
    MEDIA = "media"
    MONOTONIC = "monotonic"


@dataclass(frozen=True, slots=True)
class Incident:
    """
    Structured worker-level PPE violation incident.

    Timestamps are expressed in seconds using the
    monitoring session's selected time basis.
    """

    incident_id: str
    session_id: str

    track_id: int
    track_generation: int

    category: PPECategory
    time_basis: TimeBasis

    first_missing_at: float
    confirmed_at: float

    status: IncidentStatus = IncidentStatus.ACTIVE

    closed_at: float | None = None
    closure_reason: ClosureReason | None = None

    notification_suppressed: bool = False

    def __post_init__(self) -> None:
        """Validate incident consistency."""

        if not self.incident_id.strip():
            raise ValueError("Incident ID cannot be empty")

        if not self.session_id.strip():
            raise ValueError("Session ID cannot be empty")

        if self.track_generation < 1:
            raise ValueError(
                "Track generation must be at least one"
            )

        if not isinstance(self.category, PPECategory):
            raise ValueError("Invalid PPE category")

        if not isinstance(self.time_basis, TimeBasis):
            raise ValueError("Invalid time basis")

        if not isinstance(self.status, IncidentStatus):
            raise ValueError("Invalid incident status")

        for timestamp in (
            self.first_missing_at,
            self.confirmed_at,
        ):
            if not isfinite(timestamp) or timestamp < 0:
                raise ValueError(
                    "Incident timestamps must be finite "
                    "and non-negative"
                )

        if self.confirmed_at < self.first_missing_at:
            raise ValueError(
                "Confirmation cannot precede missing evidence"
            )

        if self.status == IncidentStatus.ACTIVE:

            if (
                self.closed_at is not None
                or self.closure_reason is not None
            ):
                raise ValueError(
                    "Active incidents cannot contain "
                    "closure information"
                )

        elif self.status == IncidentStatus.CLOSED:

            if self.closed_at is None:
                raise ValueError(
                    "Closed incidents require a closure timestamp"
                )

            if not isinstance(
                self.closure_reason,
                ClosureReason,
            ):
                raise ValueError(
                    "Closed incidents require a valid reason"
                )

            if (
                not isfinite(self.closed_at)
                or self.closed_at < self.confirmed_at
            ):
                raise ValueError(
                    "Invalid incident closure timestamp"
                )

    @property
    def confirmation_duration_seconds(self) -> float:
        """Duration of missing evidence before confirmation."""

        return self.confirmed_at - self.first_missing_at

    @property
    def active_duration_seconds(self) -> float | None:
        """Elapsed time from confirmation to closure."""

        if self.closed_at is None:
            return None

        return self.closed_at - self.confirmed_at

    @property
    def recovered(self) -> bool:
        """Return whether positive PPE recovery was confirmed."""

        return (
            self.status == IncidentStatus.CLOSED
            and self.closure_reason == ClosureReason.RECOVERED
        )

    def close(
        self,
        timestamp: float,
        reason: ClosureReason,
    ) -> "Incident":
        """
        Return a closed copy of the incident.

        Existing incident records remain immutable.
        """

        if self.status != IncidentStatus.ACTIVE:
            raise ValueError("Incident is already closed")

        return replace(
            self,
            status=IncidentStatus.CLOSED,
            closed_at=timestamp,
            closure_reason=reason,
        )

    def to_dict(self) -> dict:
        """
        Convert the incident into a JSON-compatible record.

        Suitable for reporting and future database persistence.
        """

        return {
            "incident_id": self.incident_id,
            "session_id": self.session_id,
            "track_id": self.track_id,
            "track_generation": self.track_generation,
            "category": self.category.value,
            "time_basis": self.time_basis.value,
            "first_missing_at": self.first_missing_at,
            "confirmed_at": self.confirmed_at,
            "status": self.status.value,
            "closed_at": self.closed_at,
            "closure_reason": (
                self.closure_reason.value
                if self.closure_reason is not None
                else None
            ),
            "confirmation_duration_seconds": (
                self.confirmation_duration_seconds
            ),
            "active_duration_seconds": (
                self.active_duration_seconds
            ),
            "recovered": self.recovered,
            "notification_suppressed": (
                self.notification_suppressed
            ),
        }
