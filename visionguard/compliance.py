
from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from math import isfinite
from typing import TYPE_CHECKING
from uuid import uuid4

from visionguard.compliance_config import ComplianceConfig

from visionguard.incidents import (
    Incident,
    PPECategory,
    ClosureReason,
    IncidentStatus,
    TimeBasis,
)

if TYPE_CHECKING:
    from visionguard.association import AssociationResult


# Numerical tolerance for floating-point timestamps
EPSILON = 1e-9


class EvidenceStatus(StrEnum):
    PRESENT = "present_evidence"
    MISSING = "missing_evidence"
    UNKNOWN = "unknown"
    CONFLICTING = "conflicting_evidence"


class ComplianceStatus(StrEnum):
    UNKNOWN = "unknown"
    PENDING_COMPLIANCE = "pending_compliance"
    COMPLIANT = "compliant"
    PENDING_VIOLATION = "pending_violation"
    VIOLATION_ACTIVE = "violation_active"
    PENDING_RECOVERY = "pending_recovery"


@dataclass(frozen=True, slots=True)
class CategoryCompliance:
    category: PPECategory
    status: ComplianceStatus
    observation: EvidenceStatus
    continuous_seconds: float
    active_incident_id: str | None


@dataclass(frozen=True, slots=True)
class WorkerCompliance:
    track_id: int
    track_generation: int
    timestamp: float
    helmet: CategoryCompliance
    vest: CategoryCompliance


@dataclass(frozen=True, slots=True)
class ComplianceResult:
    timestamp: float

    workers: tuple[WorkerCompliance, ...]

    created_incidents: tuple[Incident, ...]
    closed_incidents: tuple[Incident, ...]
    active_incidents: tuple[Incident, ...]

    # Each entry contains (track_id, track_generation)
    retired_workers: tuple[tuple[int, int], ...]


@dataclass(slots=True)
class _CategoryState:
    """Internal temporal state for one PPE category."""

    observation: EvidenceStatus = EvidenceStatus.UNKNOWN

    streak_started_at: float | None = None

    active_incident: Incident | None = None

    last_notification_at: float | None = None

    def interrupt_evidence(self) -> None:
        """
        Interrupt consecutive evidence accumulation without
        resolving an existing incident.
        """

        self.observation = EvidenceStatus.UNKNOWN
        self.streak_started_at = None


@dataclass(slots=True)
class _WorkerState:
    """Internal temporal state for one tracking generation."""

    track_id: int
    track_generation: int
    last_seen_at: float

    helmet: _CategoryState = field(
        default_factory=_CategoryState
    )

    vest: _CategoryState = field(
        default_factory=_CategoryState
    )

    def interrupt_evidence(self) -> None:
        self.helmet.interrupt_evidence()
        self.vest.interrupt_evidence()


class TemporalComplianceEngine:
    """
    Worker-level temporal PPE compliance engine.

    Create one engine per monitoring session.

    Video timestamps must come from media time.
    Live timestamps must come from a monotonic clock.
    """

    def __init__(
        self,
        *,
        time_basis: TimeBasis,
        config: ComplianceConfig | None = None,
        session_id: str | None = None,
    ):

        self.config = (
            config if config is not None
            else ComplianceConfig()
        )

        self.time_basis = TimeBasis(time_basis)

        if session_id is not None and not session_id.strip():
            raise ValueError("Session ID cannot be empty")

        self.session_id = (
            session_id if session_id is not None
            else uuid4().hex
        )

        self._workers: dict[int, _WorkerState] = {}

        self._generations: dict[int, int] = {}

        self._incidents: dict[str, Incident] = {}

        self._incident_sequence = 0

        self._last_timestamp: float | None = None

        self._finished = False

    @property
    def incidents(self) -> tuple[Incident, ...]:
        """Return the latest record for every session incident."""

        return tuple(self._incidents.values())

    @property
    def active_incidents(self) -> tuple[Incident, ...]:
        """Return incidents that have not been closed."""

        return tuple(
            incident
            for incident in self._incidents.values()
            if incident.status == IncidentStatus.ACTIVE
        )

    def _validate_timestamp(self, timestamp: float) -> None:

        if not isfinite(timestamp) or timestamp < 0:
            raise ValueError(
                "Timestamp must be finite and non-negative"
            )

        if (
            self._last_timestamp is not None
            and timestamp < self._last_timestamp
        ):
            raise ValueError(
                "Timestamps must be non-decreasing"
            )

    def _new_worker(
        self,
        track_id: int,
        timestamp: float,
    ) -> _WorkerState:

        generation = self._generations.get(track_id, 0) + 1

        self._generations[track_id] = generation

        worker = _WorkerState(
            track_id=track_id,
            track_generation=generation,
            last_seen_at=timestamp,
        )

        self._workers[track_id] = worker

        return worker

    def _open_incident(
        self,
        worker: _WorkerState,
        state: _CategoryState,
        category: PPECategory,
        timestamp: float,
    ) -> Incident:

        if state.active_incident is not None:
            raise RuntimeError(
                "Category already has an active incident"
            )

        if state.streak_started_at is None:
            raise RuntimeError(
                "Missing evidence streak has not started"
            )

        # Cooldown suppresses notifications, not incident records
        suppressed = (
            state.last_notification_at is not None
            and (
                timestamp - state.last_notification_at
                + EPSILON
                < self.config.incident_cooldown_seconds
            )
        )

        self._incident_sequence += 1

        incident = Incident(
            incident_id=(
                f"{self.session_id}:"
                f"{self._incident_sequence:06d}"
            ),
            session_id=self.session_id,
            track_id=worker.track_id,
            track_generation=worker.track_generation,
            category=category,
            time_basis=self.time_basis,
            first_missing_at=state.streak_started_at,
            confirmed_at=timestamp,
            notification_suppressed=suppressed,
        )

        state.active_incident = incident

        if not suppressed:
            state.last_notification_at = timestamp

        self._incidents[incident.incident_id] = incident

        return incident

    def _close_incident(
        self,
        state: _CategoryState,
        timestamp: float,
        reason: ClosureReason,
    ) -> Incident | None:

        if state.active_incident is None:
            return None

        closed = state.active_incident.close(
            timestamp=timestamp,
            reason=reason,
        )

        self._incidents[closed.incident_id] = closed

        state.active_incident = None

        return closed

    def _advance_category(
        self,
        worker: _WorkerState,
        state: _CategoryState,
        category: PPECategory,
        evidence: EvidenceStatus,
        timestamp: float,
        created: list[Incident],
        closed: list[Incident],
    ) -> CategoryCompliance:

        uncertain = evidence in (
            EvidenceStatus.UNKNOWN,
            EvidenceStatus.CONFLICTING,
        )

        if uncertain:

            # Uncertainty breaks consecutive evidence.
            # It never closes an active incident.

            state.streak_started_at = None
            state.observation = evidence

            duration = 0.0

            status = (
                ComplianceStatus.VIOLATION_ACTIVE
                if state.active_incident is not None
                else ComplianceStatus.UNKNOWN
            )

        else:

            # Begin a new streak when evidence changes or
            # a previous continuity interruption occurred.

            if (
                state.observation != evidence
                or state.streak_started_at is None
            ):
                state.streak_started_at = timestamp

            state.observation = evidence

            duration = (
                timestamp - state.streak_started_at
            )

            if evidence == EvidenceStatus.MISSING:

                if state.active_incident is not None:

                    status = ComplianceStatus.VIOLATION_ACTIVE

                elif (
                    duration + EPSILON
                    >= self.config.missing_confirmation_seconds
                ):

                    incident = self._open_incident(
                        worker=worker,
                        state=state,
                        category=category,
                        timestamp=timestamp,
                    )

                    created.append(incident)

                    status = ComplianceStatus.VIOLATION_ACTIVE

                else:

                    status = ComplianceStatus.PENDING_VIOLATION

            else:

                # Positive evidence is evaluated independently
                # of the missing-evidence streak.

                confirmed = (
                    duration + EPSILON
                    >= self.config.recovery_confirmation_seconds
                )

                if state.active_incident is not None:

                    if confirmed:

                        incident = self._close_incident(
                            state=state,
                            timestamp=timestamp,
                            reason=ClosureReason.RECOVERED,
                        )

                        if incident is not None:
                            closed.append(incident)

                        status = ComplianceStatus.COMPLIANT

                    else:

                        status = ComplianceStatus.PENDING_RECOVERY

                else:

                    status = (
                        ComplianceStatus.COMPLIANT
                        if confirmed
                        else ComplianceStatus.PENDING_COMPLIANCE
                    )

        return CategoryCompliance(
            category=category,
            status=status,
            observation=evidence,
            continuous_seconds=duration,
            active_incident_id=(
                state.active_incident.incident_id
                if state.active_incident is not None
                else None
            ),
        )

    def _retire_worker(
        self,
        worker: _WorkerState,
        timestamp: float,
        closed: list[Incident],
    ) -> None:

        for category_state in (worker.helmet, worker.vest):

            incident = self._close_incident(
                state=category_state,
                timestamp=timestamp,
                reason=ClosureReason.TRACK_LOST,
            )

            if incident is not None:
                closed.append(incident)

        del self._workers[worker.track_id]

    def update(
        self,
        association: AssociationResult,
        timestamp: float,
    ) -> ComplianceResult:
        """
        Evaluate one processed frame.

        Evidence duration is accumulated only across
        consecutive compatible observations with acceptable
        timestamp gaps.
        """

        if self._finished:
            raise RuntimeError(
                "Monitoring session has already ended"
            )

        self._validate_timestamp(timestamp)

        observed: dict[
            int,
            tuple[EvidenceStatus, EvidenceStatus],
        ] = {}

        # Validate the entire frame before changing engine state.

        for worker in association.workers:

            track_id = worker.track_id

            if type(track_id) is not int or track_id < 0:
                raise ValueError("Invalid worker tracking ID")

            if track_id in observed:
                raise ValueError(
                    f"Duplicate worker tracking ID: {track_id}"
                )

            observed[track_id] = (
                EvidenceStatus(worker.helmet.status),
                EvidenceStatus(worker.vest.status),
            )

        self._last_timestamp = timestamp

        created: list[Incident] = []
        closed: list[Incident] = []

        retired: list[tuple[int, int]] = []

        results: list[WorkerCompliance] = []

        # Retire stale workers before processing current inputs.
        # A reappearing ID receives a new tracking generation.

        for worker in tuple(self._workers.values()):

            elapsed = timestamp - worker.last_seen_at

            if (
                elapsed + EPSILON
                >= self.config.stale_worker_timeout_seconds
            ):

                retired.append(
                    (
                        worker.track_id,
                        worker.track_generation,
                    )
                )

                self._retire_worker(
                    worker=worker,
                    timestamp=timestamp,
                    closed=closed,
                )

            elif worker.track_id not in observed:

                # An explicitly unobserved frame must break
                # consecutive evidence accumulation.

                worker.interrupt_evidence()

        # Evaluate currently observed workers.

        for track_id, evidence in observed.items():

            worker = self._workers.get(track_id)

            if worker is None:

                worker = self._new_worker(
                    track_id=track_id,
                    timestamp=timestamp,
                )

            else:

                gap = timestamp - worker.last_seen_at

                if (
                    gap
                    > self.config.max_evidence_gap_seconds
                    + EPSILON
                ):
                    worker.interrupt_evidence()

                worker.last_seen_at = timestamp

            helmet = self._advance_category(
                worker=worker,
                state=worker.helmet,
                category=PPECategory.HELMET,
                evidence=evidence[0],
                timestamp=timestamp,
                created=created,
                closed=closed,
            )

            vest = self._advance_category(
                worker=worker,
                state=worker.vest,
                category=PPECategory.VEST,
                evidence=evidence[1],
                timestamp=timestamp,
                created=created,
                closed=closed,
            )

            results.append(
                WorkerCompliance(
                    track_id=track_id,
                    track_generation=worker.track_generation,
                    timestamp=timestamp,
                    helmet=helmet,
                    vest=vest,
                )
            )

        return ComplianceResult(
            timestamp=timestamp,
            workers=tuple(results),
            created_incidents=tuple(created),
            closed_incidents=tuple(closed),
            active_incidents=self.active_incidents,
            retired_workers=tuple(retired),
        )

    def end_session(
        self,
        timestamp: float | None = None,
    ) -> tuple[Incident, ...]:
        """
        Terminate the monitoring session.

        Unresolved incidents are closed as session-ended,
        not as confirmed recovery.
        """

        if self._finished:
            return ()

        if timestamp is None:
            timestamp = (
                self._last_timestamp
                if self._last_timestamp is not None
                else 0.0
            )

        self._validate_timestamp(timestamp)

        closed: list[Incident] = []

        for worker in self._workers.values():

            for state in (worker.helmet, worker.vest):

                incident = self._close_incident(
                    state=state,
                    timestamp=timestamp,
                    reason=ClosureReason.SESSION_ENDED,
                )

                if incident is not None:
                    closed.append(incident)

        self._workers.clear()

        self._last_timestamp = timestamp

        self._finished = True

        return tuple(closed)
