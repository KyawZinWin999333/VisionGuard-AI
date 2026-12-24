from collections import Counter
from dataclasses import asdict

from visionguard.association import AssociationResult

from visionguard.compliance import (
    ComplianceResult,
    TemporalComplianceEngine,
)


class MonitoringStatistics:

    def __init__(self):

        self.frame_count = 0
        self.worker_observations = 0

        self.track_ids = set()
        self.track_generations = set()

        self.helmet_observations = Counter()
        self.vest_observations = Counter()

        self.helmet_compliance = Counter()
        self.vest_compliance = Counter()

        self.unassigned_reasons = Counter()

        self.peak_active_incidents = 0

        self.compliance_total_seconds = 0.0
        self.compliance_peak_seconds = 0.0

        self.retired_workers = 0

    def observe(
        self,
        association: AssociationResult,
        compliance: ComplianceResult,
        compliance_seconds: float,
    ) -> None:

        self.frame_count += 1

        for worker in association.workers:

            self.track_ids.add(worker.track_id)
            self.worker_observations += 1

            self.helmet_observations[
                worker.helmet.status
            ] += 1

            self.vest_observations[
                worker.vest.status
            ] += 1

        for worker in compliance.workers:

            self.track_generations.add(
                (worker.track_id, worker.track_generation)
            )

            self.helmet_compliance[
                worker.helmet.status.value
            ] += 1

            self.vest_compliance[
                worker.vest.status.value
            ] += 1

        for item in association.unassigned:
            self.unassigned_reasons[item.reason] += 1

        self.peak_active_incidents = max(
            self.peak_active_incidents,
            len(compliance.active_incidents),
        )

        self.retired_workers += len(
            compliance.retired_workers
        )

        self.compliance_total_seconds += compliance_seconds

        self.compliance_peak_seconds = max(
            self.compliance_peak_seconds,
            compliance_seconds,
        )

    def build_summary(
        self,
        engine: TemporalComplianceEngine,
        active_before_end: int,
    ) -> dict:

        incidents = engine.incidents

        categories = Counter(
            incident.category.value
            for incident in incidents
        )

        closure_reasons = Counter(
            incident.closure_reason.value
            for incident in incidents
            if incident.closure_reason is not None
        )

        mean_ms = (
            self.compliance_total_seconds
            / self.frame_count * 1000
            if self.frame_count
            else 0.0
        )

        return {
            "session_id": engine.session_id,
            "time_basis": engine.time_basis.value,
            "compliance_config": asdict(engine.config),
            "frames_processed": self.frame_count,
            "unique_tracking_ids": len(self.track_ids),
            "unique_track_generations": len(
                self.track_generations
            ),
            "worker_frame_observations": (
                self.worker_observations
            ),
            "helmet_observations": dict(
                self.helmet_observations
            ),
            "vest_observations": dict(
                self.vest_observations
            ),
            "helmet_compliance_states": dict(
                self.helmet_compliance
            ),
            "vest_compliance_states": dict(
                self.vest_compliance
            ),
            "unassigned_ppe_reasons": dict(
                self.unassigned_reasons
            ),
            "retired_workers": self.retired_workers,
            "incidents_total": len(incidents),
            "incidents_by_category": dict(categories),
            "incident_closure_reasons": dict(
                closure_reasons
            ),
            "recovered_incidents": sum(
                incident.recovered
                for incident in incidents
            ),
            "notification_suppressed_count": sum(
                incident.notification_suppressed
                for incident in incidents
            ),
            "peak_active_incidents": (
                self.peak_active_incidents
            ),
            "active_incidents_before_session_end": (
                active_before_end
            ),
            "active_incidents_after_session_end": len(
                engine.active_incidents
            ),
            "compliance_update_mean_ms": round(
                mean_ms, 4
            ),
            "compliance_update_peak_ms": round(
                self.compliance_peak_seconds * 1000, 4
            ),
            "incidents": [
                incident.to_dict()
                for incident in incidents
            ],
            "note": (
                "Model-based potential PPE violations. "
                "Engineering thresholds are not validated "
                "safety standards. Human review is required."
            ),
        }
