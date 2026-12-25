from dataclasses import asdict
from math import isfinite
from time import monotonic

from backend.db.database import get_session_factory

from backend.repositories.monitoring import (
    MonitoringRepository,
)
from backend.repositories.incidents import (
    IncidentRepository,
)

from visionguard.compliance import (
    ComplianceResult,
    TemporalComplianceEngine,
)


class MonitoringPersistence:
    """
    Persist monitoring sessions and incident lifecycle
    changes without writing every processed frame.
    """

    def __init__(
        self,
        engine: TemporalComplianceEngine,
        *,
        source_type: str,
        source_label: str,
        model_file: str,
        inference_size: int,
        checkpoint_seconds: float = 5.0,
        session_factory=None,
    ):

        if (
            not isfinite(checkpoint_seconds)
            or checkpoint_seconds <= 0
        ):
            raise ValueError("Invalid checkpoint interval")

        self.engine = engine

        self.source_type = source_type
        self.source_label = source_label
        self.model_file = model_file
        self.inference_size = inference_size

        self.checkpoint_seconds = checkpoint_seconds

        self.session_factory = (
            session_factory
            if session_factory is not None
            else get_session_factory()
        )

        self.first_timestamp = None
        self.last_timestamp = None

        self._last_flush_at = None
        self._started = False
        self._final_outcome = None

    @property
    def session_id(self) -> str:
        return self.engine.session_id

    @property
    def started(self) -> bool:
        return self._started

    @property
    def finished(self) -> bool:
        return self._final_outcome is not None

    def start(self) -> None:
        """Create and start a persistent monitoring session."""

        if self.started:
            raise RuntimeError("Persistence already started")

        with self.session_factory.begin() as db:

            repository = MonitoringRepository(db)

            repository.create_session(
                session_id=self.session_id,
                source_type=self.source_type,
                source_label=self.source_label,
                model_file=self.model_file,
                inference_size=self.inference_size,
                time_basis=self.engine.time_basis.value,
                config_snapshot=asdict(self.engine.config),
            )

            repository.start_session(
                self.session_id
            )

        self._started = True

    def observe(
        self,
        compliance: ComplianceResult,
    ) -> None:
        """
        Persist incident events immediately.
        Checkpoint observation timestamps periodically.
        """

        if not self.started or self.finished:
            raise RuntimeError(
                "Persistence session is not running"
            )

        timestamp = compliance.timestamp

        if not isfinite(timestamp) or timestamp < 0:
            raise ValueError("Invalid observation timestamp")

        if (
            self.last_timestamp is not None
            and timestamp < self.last_timestamp
        ):
            raise ValueError(
                "Observation timestamp cannot go backwards"
            )

        events = (
            *compliance.created_incidents,
            *compliance.closed_incidents,
        )

        for incident in events:
            if (
                incident.session_id != self.session_id
                or incident.time_basis != self.engine.time_basis
            ):
                raise ValueError(
                    "Incident does not belong to this session"
                )

        if self.first_timestamp is None:
            self.first_timestamp = timestamp

        self.last_timestamp = timestamp

        now = monotonic()

        checkpoint_due = (
            self._last_flush_at is None
            or now - self._last_flush_at
            >= self.checkpoint_seconds
        )

        # No unnecessary database transaction per frame.
        if not events and not checkpoint_due:
            return

        with self.session_factory.begin() as db:

            monitoring = MonitoringRepository(db)
            incidents = IncidentRepository(db)

            monitoring.record_observation_time(
                self.session_id,
                self.first_timestamp,
                self.last_timestamp,
            )

            for incident in events:
                incidents.save(incident)

        # Update checkpoint only after successful commit.
        self._last_flush_at = monotonic()

    def finish(
        self,
        summary: dict,
        *,
        end_reason: str,
        status: str = "completed",
    ) -> None:
        """
        Persist final incident snapshots, aggregated
        statistics and session termination atomically.
        """

        if not self.started:
            raise RuntimeError(
                "Persistence session has not started"
            )

        if self.finished:
            if self._final_outcome != (status, end_reason):
                raise ValueError(
                    "Conflicting session finalization"
                )

            return

        if self.engine.active_incidents:
            raise RuntimeError(
                "End the compliance engine before finalizing"
            )

        if (
            summary.get("session_id") != self.session_id
            or summary.get("time_basis")
            != self.engine.time_basis.value
        ):
            raise ValueError("Final summary does not match session")

        if summary.get("active_incidents_after_session_end") != 0:
            raise ValueError("Final summary contains active incidents")

        if summary.get("incidents_total") != len(
            self.engine.incidents
        ):
            raise ValueError("Final incident count mismatch")

        # Idempotent if the engine has already been ended.
        self.engine.end_session()

        with self.session_factory.begin() as db:

            monitoring = MonitoringRepository(db)
            incidents = IncidentRepository(db)

            if self.first_timestamp is not None:

                monitoring.record_observation_time(
                    self.session_id,
                    self.first_timestamp,
                    self.last_timestamp,
                )

            # Reconcile every final incident snapshot.
            # This also preserves incident IDs and human reviews.
            for incident in self.engine.incidents:
                incidents.save(incident)

            monitoring.save_statistics(
                self.session_id,
                summary,
            )

            monitoring.finish_session(
                self.session_id,
                end_reason=end_reason,
                status=status,
            )

        self._final_outcome = (status, end_reason)