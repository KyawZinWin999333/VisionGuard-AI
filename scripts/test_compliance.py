
import unittest
from types import SimpleNamespace

from visionguard.compliance import (
    TemporalComplianceEngine,
    ComplianceStatus,
    EvidenceStatus,
)

from visionguard.compliance_config import ComplianceConfig

from visionguard.incidents import (
    TimeBasis,
    PPECategory,
    IncidentStatus,
    ClosureReason,
)


PRESENT = "present_evidence"
MISSING = "missing_evidence"
UNKNOWN = "unknown"
CONFLICTING = "conflicting_evidence"


def frame(*workers):
    """Create synthetic worker observations."""

    return SimpleNamespace(
        workers=tuple(
            SimpleNamespace(
                track_id=track_id,
                helmet=SimpleNamespace(status=helmet),
                vest=SimpleNamespace(status=vest),
            )
            for track_id, helmet, vest in workers
        )
    )


def one(
    helmet=MISSING,
    vest=PRESENT,
    track_id=7,
):
    return frame((track_id, helmet, vest))


class TestTemporalCompliance(unittest.TestCase):

    def new_engine(self, config=None, session_id="unit-test"):
        return TemporalComplianceEngine(
            time_basis=TimeBasis.MEDIA,
            config=config,
            session_id=session_id,
        )

    def open_helmet(self, engine):
        """Confirm one helmet incident at exactly 2 seconds."""

        for step in range(5):
            result = engine.update(
                one(),
                timestamp=step / 2,
            )

        self.assertEqual(len(result.created_incidents), 1)

        return result

    def test_01_missing_confirmation_boundary(self):

        engine = self.new_engine()

        for t in [0.0, 0.4, 0.8, 1.2, 1.6, 1.999]:

            result = engine.update(one(), t)

            self.assertEqual(
                result.workers[0].helmet.status,
                ComplianceStatus.PENDING_VIOLATION,
            )

            self.assertEqual(len(engine.incidents), 0)

        result = engine.update(one(), 2.0)

        self.assertEqual(
            result.workers[0].helmet.status,
            ComplianceStatus.VIOLATION_ACTIVE,
        )

        self.assertEqual(len(result.created_incidents), 1)

        incident = result.created_incidents[0]

        self.assertEqual(incident.first_missing_at, 0.0)
        self.assertEqual(incident.confirmed_at, 2.0)

    def test_02_transient_missing_evidence(self):

        engine = self.new_engine()

        for t in [0.0, 0.5, 1.0]:
            engine.update(one(), t)

        for t in [1.5, 2.0, 2.5]:
            result = engine.update(one(PRESENT), t)

        self.assertEqual(len(engine.incidents), 0)

        self.assertEqual(
            result.workers[0].helmet.status,
            ComplianceStatus.COMPLIANT,
        )

    def test_03_uncertainty_interrupts_missing_streak(self):

        for uncertainty in [UNKNOWN, CONFLICTING]:

            with self.subTest(evidence=uncertainty):

                engine = self.new_engine()

                for t in [0.0, 0.5, 1.0]:
                    engine.update(one(), t)

                result = engine.update(
                    one(uncertainty),
                    1.5,
                )

                self.assertEqual(
                    result.workers[0].helmet.continuous_seconds,
                    0.0,
                )

                for t in [2.0, 2.5, 3.0, 3.5]:

                    engine.update(one(), t)

                    self.assertEqual(len(engine.incidents), 0)

                result = engine.update(one(), 4.0)

                self.assertEqual(
                    len(result.created_incidents),
                    1,
                )

                self.assertEqual(
                    result.created_incidents[0].first_missing_at,
                    2.0,
                )

    def test_04_uncertain_evidence_never_confirms_violation(self):

        engine = self.new_engine()

        for step in range(30):

            evidence = (
                UNKNOWN if step % 2 == 0
                else CONFLICTING
            )

            result = engine.update(
                one(evidence),
                step / 4,
            )

            self.assertEqual(
                result.workers[0].helmet.status,
                ComplianceStatus.UNKNOWN,
            )

        self.assertEqual(len(engine.incidents), 0)

    def test_05_persistent_violation_no_duplicates(self):

        engine = self.new_engine()

        self.open_helmet(engine)

        for step in range(5, 41):

            result = engine.update(one(), step / 2)

            self.assertEqual(
                len(result.created_incidents),
                0,
            )

        self.assertEqual(len(engine.incidents), 1)
        self.assertEqual(len(engine.active_incidents), 1)

    def test_06_recovery_confirmation(self):

        engine = self.new_engine()

        self.open_helmet(engine)

        for t in [2.5, 3.0]:

            result = engine.update(one(PRESENT), t)

            self.assertEqual(
                result.workers[0].helmet.status,
                ComplianceStatus.PENDING_RECOVERY,
            )

            self.assertEqual(len(result.closed_incidents), 0)

        result = engine.update(one(PRESENT), 3.5)

        self.assertEqual(len(result.closed_incidents), 1)

        incident = result.closed_incidents[0]

        self.assertEqual(
            incident.closure_reason,
            ClosureReason.RECOVERED,
        )

        self.assertTrue(incident.recovered)

        self.assertEqual(len(engine.active_incidents), 0)

    def test_07_uncertainty_interrupts_recovery(self):

        engine = self.new_engine()

        self.open_helmet(engine)

        engine.update(one(PRESENT), 2.5)

        result = engine.update(one(UNKNOWN), 3.0)

        self.assertEqual(
            result.workers[0].helmet.observation,
            EvidenceStatus.UNKNOWN,
        )

        self.assertEqual(len(engine.active_incidents), 1)

        engine.update(one(PRESENT), 3.5)

        result = engine.update(one(CONFLICTING), 4.0)

        self.assertEqual(len(engine.active_incidents), 1)

        self.assertEqual(
            result.workers[0].helmet.observation,
            EvidenceStatus.CONFLICTING,
        )

        for t in [4.5, 5.0]:
            result = engine.update(one(PRESENT), t)
            self.assertEqual(len(engine.active_incidents), 1)

        result = engine.update(one(PRESENT), 5.5)

        self.assertEqual(len(result.closed_incidents), 1)

        self.assertTrue(result.closed_incidents[0].recovered)

    def test_08_initial_compliance_requires_confirmation(self):

        engine = self.new_engine()

        for t in [0.0, 0.5]:

            result = engine.update(one(PRESENT), t)

            self.assertEqual(
                result.workers[0].helmet.status,
                ComplianceStatus.PENDING_COMPLIANCE,
            )

        result = engine.update(one(PRESENT), 1.0)

        self.assertEqual(
            result.workers[0].helmet.status,
            ComplianceStatus.COMPLIANT,
        )

    def test_09_timestamp_gap_interrupts_missing_evidence(self):

        engine = self.new_engine()

        for t in [0.0, 0.5, 1.0]:
            engine.update(one(), t)

        result = engine.update(one(), 3.0)

        self.assertEqual(
            result.workers[0].helmet.continuous_seconds,
            0.0,
        )

        self.assertEqual(len(engine.incidents), 0)

        for t in [3.5, 4.0, 4.5]:
            engine.update(one(), t)
            self.assertEqual(len(engine.incidents), 0)

        result = engine.update(one(), 5.0)

        self.assertEqual(len(result.created_incidents), 1)

        self.assertEqual(
            result.created_incidents[0].first_missing_at,
            3.0,
        )

    def test_10_timestamp_gap_interrupts_recovery(self):

        engine = self.new_engine()

        self.open_helmet(engine)

        engine.update(one(PRESENT), 2.5)
        engine.update(one(PRESENT), 3.0)

        result = engine.update(one(PRESENT), 4.0)

        self.assertEqual(
            result.workers[0].helmet.continuous_seconds,
            0.0,
        )

        result = engine.update(one(PRESENT), 4.5)

        self.assertEqual(len(engine.active_incidents), 1)

        result = engine.update(one(PRESENT), 5.0)

        self.assertEqual(len(result.closed_incidents), 1)

    def test_11_absent_worker_interrupts_evidence(self):

        engine = self.new_engine()

        engine.update(one(), 0.0)
        engine.update(one(), 0.5)

        # Worker is absent, despite a short timestamp gap.
        result = engine.update(frame(), 0.75)

        self.assertEqual(len(result.workers), 0)

        result = engine.update(one(), 1.0)

        self.assertEqual(
            result.workers[0].helmet.continuous_seconds,
            0.0,
        )

        for t in [1.5, 2.0, 2.5]:
            engine.update(one(), t)
            self.assertEqual(len(engine.incidents), 0)

        result = engine.update(one(), 3.0)

        self.assertEqual(len(result.created_incidents), 1)

    def test_12_different_processing_fps(self):

        for fps in [2, 5, 10, 24, 30]:

            with self.subTest(fps=fps):

                engine = self.new_engine()

                for i in range(2 * fps):

                    engine.update(one(), i / fps)

                    self.assertEqual(len(engine.incidents), 0)

                result = engine.update(one(), 2.0)

                self.assertEqual(
                    len(result.created_incidents),
                    1,
                )

                self.assertAlmostEqual(
                    result.created_incidents[0].confirmed_at,
                    2.0,
                )

    def test_13_irregular_frame_intervals(self):

        engine = self.new_engine()

        timestamps = [
            0.0,
            0.17,
            0.47,
            0.90,
            1.21,
            1.68,
            1.99,
        ]

        for t in timestamps:

            engine.update(one(), t)

            self.assertEqual(len(engine.incidents), 0)

        result = engine.update(one(), 2.21)

        self.assertEqual(len(result.created_incidents), 1)

        self.assertAlmostEqual(
            result.created_incidents[0].confirmed_at,
            2.21,
        )

    def test_14_duplicate_timestamps_do_not_add_duration(self):

        engine = self.new_engine()

        for _ in range(100):

            result = engine.update(one(), 0.0)

            self.assertEqual(
                result.workers[0].helmet.continuous_seconds,
                0.0,
            )

        self.assertEqual(len(engine.incidents), 0)

    def test_15_multiple_workers_are_independent(self):

        engine = self.new_engine()

        for step in range(5):

            result = engine.update(
                frame(
                    (7, MISSING, PRESENT),
                    (8, PRESENT, MISSING),
                ),
                step / 2,
            )

        self.assertEqual(len(result.created_incidents), 2)

        categories = {
            (incident.track_id, incident.category)
            for incident in result.created_incidents
        }

        self.assertEqual(
            categories,
            {
                (7, PPECategory.HELMET),
                (8, PPECategory.VEST),
            },
        )

        for t in [2.5, 3.0, 3.5]:

            result = engine.update(
                frame(
                    (7, PRESENT, PRESENT),
                    (8, PRESENT, MISSING),
                ),
                t,
            )

        self.assertEqual(len(result.closed_incidents), 1)

        self.assertEqual(
            result.closed_incidents[0].track_id,
            7,
        )

        self.assertEqual(len(engine.active_incidents), 1)

        self.assertEqual(
            engine.active_incidents[0].track_id,
            8,
        )

    def test_16_helmet_and_vest_are_independent(self):

        engine = self.new_engine()

        for step in range(5):

            result = engine.update(
                one(MISSING, MISSING),
                step / 2,
            )

        self.assertEqual(len(result.created_incidents), 2)

        for t in [2.5, 3.0, 3.5]:

            result = engine.update(
                one(PRESENT, MISSING),
                t,
            )

        self.assertEqual(len(result.closed_incidents), 1)

        self.assertEqual(
            result.closed_incidents[0].category,
            PPECategory.HELMET,
        )

        self.assertEqual(
            result.workers[0].helmet.status,
            ComplianceStatus.COMPLIANT,
        )

        self.assertEqual(
            result.workers[0].vest.status,
            ComplianceStatus.VIOLATION_ACTIVE,
        )

    def test_17_tracking_loss_is_not_recovery(self):

        engine = self.new_engine()

        self.open_helmet(engine)

        result = engine.update(frame(), 6.9)

        self.assertEqual(len(engine.active_incidents), 1)
        self.assertEqual(len(result.retired_workers), 0)

        result = engine.update(frame(), 7.0)

        self.assertEqual(result.retired_workers, ((7, 1),))

        self.assertEqual(len(result.closed_incidents), 1)

        incident = result.closed_incidents[0]

        self.assertEqual(
            incident.closure_reason,
            ClosureReason.TRACK_LOST,
        )

        self.assertFalse(incident.recovered)

        self.assertEqual(
            incident.status,
            IncidentStatus.CLOSED,
        )

        self.assertEqual(len(engine.active_incidents), 0)

    def test_18_reused_tracking_id_gets_new_generation(self):

        engine = self.new_engine()

        self.open_helmet(engine)

        original_id = engine.incidents[0].incident_id

        # Same ID reappears after the stale timeout.
        result = engine.update(one(), 7.0)

        self.assertEqual(
            result.workers[0].track_generation,
            2,
        )

        self.assertEqual(result.retired_workers, ((7, 1),))

        self.assertEqual(
            result.workers[0].helmet.continuous_seconds,
            0.0,
        )

        self.assertEqual(len(result.created_incidents), 0)

        for t in [7.5, 8.0, 8.5, 9.0]:
            result = engine.update(one(), t)

        self.assertEqual(len(result.created_incidents), 1)

        new_incident = result.created_incidents[0]

        self.assertEqual(new_incident.track_generation, 2)

        self.assertNotEqual(
            new_incident.incident_id,
            original_id,
        )

        self.assertFalse(
            new_incident.notification_suppressed
        )

    def test_19_cooldown_does_not_hide_new_incidents(self):

        engine = self.new_engine()

        self.open_helmet(engine)

        self.assertFalse(
            engine.incidents[0].notification_suppressed
        )

        for t in [2.5, 3.0, 3.5]:
            engine.update(one(PRESENT), t)

        for t in [4.0, 4.5, 5.0, 5.5, 6.0]:
            result = engine.update(one(), t)

        self.assertEqual(len(engine.incidents), 2)

        self.assertTrue(
            result.created_incidents[0].notification_suppressed
        )

        for t in [6.5, 7.0, 7.5]:
            engine.update(one(PRESENT), t)

        # The next incident is confirmed at 12 seconds,
        # exactly 10 seconds after the first notification.

        for t in [10.0, 10.5, 11.0, 11.5, 12.0]:
            result = engine.update(one(), t)

        self.assertEqual(len(engine.incidents), 3)

        self.assertFalse(
            result.created_incidents[0].notification_suppressed
        )

    def test_20_zero_cooldown_disables_suppression(self):

        config = ComplianceConfig(
            incident_cooldown_seconds=0.0
        )

        engine = self.new_engine(config=config)

        self.open_helmet(engine)

        for t in [2.5, 3.0, 3.5]:
            engine.update(one(PRESENT), t)

        for t in [4.0, 4.5, 5.0, 5.5, 6.0]:
            result = engine.update(one(), t)

        self.assertEqual(len(engine.incidents), 2)

        self.assertFalse(
            result.created_incidents[0].notification_suppressed
        )

    def test_21_invalid_timestamps_are_rejected(self):

        engine = self.new_engine()

        engine.update(one(), 0.0)
        engine.update(one(), 0.5)

        for invalid in [
            -1.0,
            0.4,
            float("nan"),
            float("inf"),
        ]:

            with self.subTest(timestamp=invalid):

                with self.assertRaises(ValueError):
                    engine.update(one(), invalid)

        for t in [1.0, 1.5, 2.0]:
            result = engine.update(one(), t)

        self.assertEqual(len(result.created_incidents), 1)

    def test_22_invalid_frames_do_not_corrupt_state(self):

        engine = self.new_engine()

        engine.update(one(), 0.0)

        duplicate = frame(
            (7, MISSING, PRESENT),
            (7, PRESENT, PRESENT),
        )

        with self.assertRaises(ValueError):
            engine.update(duplicate, 1.5)

        with self.assertRaises(ValueError):
            engine.update(one("invalid_status"), 1.5)

        # A timestamp earlier than rejected frames remains valid.
        for t in [0.5, 1.0, 1.5, 2.0]:
            result = engine.update(one(), t)

        self.assertEqual(len(result.created_incidents), 1)

        self.assertEqual(
            result.created_incidents[0].first_missing_at,
            0.0,
        )

    def test_23_session_termination_and_isolation(self):

        first = self.new_engine(session_id="session-one")

        self.open_helmet(first)

        closed = first.end_session()

        self.assertEqual(len(closed), 1)

        self.assertEqual(
            closed[0].closure_reason,
            ClosureReason.SESSION_ENDED,
        )

        self.assertFalse(closed[0].recovered)

        self.assertEqual(len(first.active_incidents), 0)

        self.assertEqual(first.end_session(), ())

        with self.assertRaises(RuntimeError):
            first.update(one(), 2.5)

        second = self.new_engine(session_id="session-two")

        result = second.update(one(), 0.0)

        self.assertEqual(
            result.workers[0].track_generation,
            1,
        )

        self.assertEqual(
            result.workers[0].helmet.continuous_seconds,
            0.0,
        )

        self.assertEqual(len(second.incidents), 0)

        for t in [0.5, 1.0, 1.5, 2.0]:
            second.update(one(), t)

        self.assertNotEqual(
            first.incidents[0].incident_id,
            second.incidents[0].incident_id,
        )

    def test_24_real_association_interface(self):

        # Verify compatibility with actual Day 3 classes.
        from visionguard.association import (
            PPEEvidence,
            WorkerPPEObservation,
            AssociationResult,
            build_observation,
        )

        helmet_evidence = PPEEvidence(
            detection_index=1,
            class_id=3,
            confidence=0.90,
            association_score=0.95,
        )

        vest_evidence = PPEEvidence(
            detection_index=2,
            class_id=2,
            confidence=0.90,
            association_score=0.95,
        )

        worker = WorkerPPEObservation(
            track_id=7,
            helmet=build_observation(
                [helmet_evidence],
                positive_class=1,
                negative_class=3,
            ),
            vest=build_observation(
                [vest_evidence],
                positive_class=2,
                negative_class=4,
            ),
        )

        association = AssociationResult(
            workers=(worker,),
            unassigned=(),
        )

        engine = self.new_engine()

        for step in range(5):
            result = engine.update(
                association,
                step / 2,
            )

        self.assertEqual(len(result.created_incidents), 1)

        self.assertEqual(
            result.created_incidents[0].category,
            PPECategory.HELMET,
        )

        self.assertEqual(
            result.workers[0].vest.status,
            ComplianceStatus.COMPLIANT,
        )

    def test_25_configuration_validation(self):

        invalid_configurations = [
            {"missing_confirmation_seconds": -1.0},
            {"recovery_confirmation_seconds": 0.0},
            {"incident_cooldown_seconds": -1.0},
            {"stale_worker_timeout_seconds": float("inf")},
            {"max_evidence_gap_seconds": float("nan")},
            {"max_evidence_gap_seconds": 5.0},
        ]

        for settings in invalid_configurations:

            with self.subTest(settings=settings):

                with self.assertRaises(ValueError):
                    ComplianceConfig(**settings)


if __name__ == "__main__":
    unittest.main(verbosity=2)
