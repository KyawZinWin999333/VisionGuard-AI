import argparse
import json

from pathlib import Path
from time import perf_counter, monotonic

import cv2

from visionguard.detection import PPEDetectionService
from visionguard.tracking import PersonTrackingService
from visionguard.association import PPEAssociationService

from visionguard.tracking_visualization import (
    draw_tracked_detections,
)

from visionguard.compliance import (
    TemporalComplianceEngine,
)

from visionguard.incidents import TimeBasis

from visionguard.compliance_visualization import (
    draw_compliance_panel,
)

from visionguard.compliance_reporting import (
    MonitoringStatistics,
)


ROOT = Path(__file__).resolve().parents[1]

REPORT_DIR = ROOT / "reports"

WINDOW_NAME = "VisionGuard AI - Live Temporal Compliance"


def main():

    parser = argparse.ArgumentParser(
        description=(
            "VisionGuard AI temporal webcam monitoring"
        )
    )

    parser.add_argument(
        "--camera",
        type=int,
        default=0,
    )

    parser.add_argument(
        "--imgsz",
        type=int,
        choices=[640, 960],
        default=960,
    )

    parser.add_argument(
        "--max-frames",
        type=int,
        default=300,
    )

    parser.add_argument(
        "--persist",
        action="store_true",
        help="Save monitoring sessions and incidents to the database",
    )

    args = parser.parse_args()

    if args.max_frames <= 0:
        raise ValueError("Maximum frames must be positive")

    print("\n=== VISIONGUARD AI: LIVE TEMPORAL MONITORING ===")

    detector = PPEDetectionService()
    tracker = PersonTrackingService()
    associator = PPEAssociationService()

    engine = TemporalComplianceEngine(
        time_basis=TimeBasis.MONOTONIC,
    )

    stats = MonitoringStatistics()

    active_before_end = None
    summary = None
    persistence = None

    report_path = REPORT_DIR / (
        f"day4_live_monitor_{args.imgsz}.json"
    )

    if args.persist:
        from backend.services.persistence import MonitoringPersistence
        from backend.services.monitoring_failure import finalize_failed_monitoring

        report_path = REPORT_DIR / (
            f"day5_webcam_{engine.session_id}.json"
        )

        persistence = MonitoringPersistence(
            engine,
            source_type='webcam',
            source_label=f"webcam_{args.camera}",
            model_file=detector.model_path.name,
            inference_size=args.imgsz,
        )

    try:
        cap = cv2.VideoCapture(args.camera)

        start = None
        elapsed = 0.0

        first_timestamp = None
        last_timestamp = None

        session_end_reason = "frame_limit"

        try:

            if not cap.isOpened():
                raise RuntimeError("Cannot open webcam")

            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

            cv2.namedWindow(
                WINDOW_NAME,
                cv2.WINDOW_NORMAL,
            )

            print(f"Session ID: {engine.session_id}")
            print("Time basis: Monotonic clock")
            print("Live monitoring started")
            print("Press Q or ESC to exit")

            if persistence is not None:
                persistence.start()

            start = perf_counter()

            session_origin = monotonic()

            while stats.frame_count < args.max_frames:

                success, frame = cap.read()

                if not success:

                    session_end_reason = "capture_read_failed"

                    print("Cannot read camera frame")

                    break

                # Record frame delivery time before AI processing.
                timestamp = monotonic() - session_origin

                if stats.frame_count == 0:

                    height, width = frame.shape[:2]

                    print(
                        f"Camera resolution: {width} x {height}"
                    )

                # 1. AI detection.
                result = detector.detect(
                    frame,
                    imgsz=args.imgsz,
                    conf=0.10,
                )

                # 2. Person tracking.
                tracks = tracker.update(result)

                # 3. Worker-level PPE association.
                observations = associator.associate(
                    result,
                    tracks,
                )

                # 4. Temporal compliance.
                compliance_start = perf_counter()

                compliance = engine.update(
                    observations,
                    timestamp=timestamp,
                )

                compliance_seconds = (
                    perf_counter() - compliance_start
                )

                if persistence is not None:
                    persistence.observe(compliance)

                # 5. Draw tracked detections.
                annotated = draw_tracked_detections(
                    frame,
                    result,
                    tracks,
                )

                # 6. Draw temporal compliance panel.
                monitored = draw_compliance_panel(
                    annotated,
                    observations,
                    compliance,
                )

                cv2.imshow(
                    WINDOW_NAME,
                    monitored,
                )

                key = cv2.waitKey(1) & 0xFF

                if first_timestamp is None:
                    first_timestamp = timestamp

                last_timestamp = timestamp

                # 7. Collect monitoring statistics.
                stats.observe(
                    observations,
                    compliance,
                    compliance_seconds,
                )

                # 8. Report incident lifecycle events.
                for incident in compliance.created_incidents:

                    print(
                        f"[INCIDENT RECORDED] "
                        f"Worker #{incident.track_id} | "
                        f"{incident.category.value} | "
                        f"Session time="
                        f"{incident.confirmed_at:.2f}s | "
                        f"Notification suppressed="
                        f"{incident.notification_suppressed}"
                    )

                for incident in compliance.closed_incidents:

                    print(
                        f"[INCIDENT CLOSED] "
                        f"Worker #{incident.track_id} | "
                        f"{incident.category.value} | "
                        f"{incident.closure_reason.value}"
                    )

                if stats.frame_count % 30 == 0:

                    print(
                        f"Frame {stats.frame_count} | "
                        f"Time={timestamp:.2f}s | "
                        f"Workers={len(tracks)} | "
                        f"Active incidents="
                        f"{len(compliance.active_incidents)}"
                    )

                if key in (ord("q"), ord("Q"), 27):

                    session_end_reason = "user_exit"

                    break

                try:

                    if cv2.getWindowProperty(
                        WINDOW_NAME,
                        cv2.WND_PROP_VISIBLE,
                    ) < 1:

                        session_end_reason = "window_closed"

                        break

                except cv2.error:

                    session_end_reason = "window_unavailable"

                    break

        except KeyboardInterrupt:

            session_end_reason = "keyboard_interrupt"

            print("\nMonitoring interrupted by user.")

        finally:

            if start is not None:

                elapsed = perf_counter() - start

            cap.release()

            cv2.destroyAllWindows()

            active_before_end = len(engine.active_incidents)

            # Close unresolved incidents without assuming recovery.
            engine.end_session()

        if stats.frame_count == 0:
            raise RuntimeError("No webcam frames processed")

        summary = {
            "source": f"webcam_{args.camera}",
            "model": detector.model_path.name,

            "inference_size": args.imgsz,

            "camera_width": width,
            "camera_height": height,

            "timestamp_source": "time.monotonic",

            "first_observation_timestamp": first_timestamp,

            "last_observation_timestamp": last_timestamp,

            "observed_time_span_seconds": round(
                last_timestamp - first_timestamp,
                3,
            ),

            "session_end_reason": session_end_reason,

            "monitoring_seconds": round(elapsed, 3),

            "pipeline_fps": round(
                stats.frame_count / elapsed,
                3,
            ),

            **stats.build_summary(
                engine,
                active_before_end,
            ),
        }

        REPORT_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        report_path.write_text(
            json.dumps(summary, indent=4),
            encoding="utf-8",
        )

        if persistence is not None:
            if session_end_reason == "keyboard_interrupt":
                final_status = "interrupted"
            elif session_end_reason in (
                "capture_read_failed",
                "window_unavailable",
            ):
                final_status = "failed"
            else:
                final_status = "completed"

            persistence.finish(
                summary,
                end_reason=session_end_reason,
                status=final_status,
            )

            print("[DATABASE] Session persisted:", engine.session_id)

        print("\n=== LIVE TEMPORAL MONITORING SUMMARY ===")

        print(json.dumps(summary, indent=4))

        print(f"\nSaved report: {report_path}")

        print("\n=== LIVE MONITORING COMPLETED ===")
    except (Exception, KeyboardInterrupt) as exc:
        if (
            persistence is not None
            and persistence.started
            and not persistence.finished
        ):
            finalize_failed_monitoring(
                persistence,
                stats,
                report_path=report_path,
                active_before_end=active_before_end,
                summary=summary,
                error=exc,
                interrupted=(
                    isinstance(exc, KeyboardInterrupt)
                    or session_end_reason == "keyboard_interrupt"
                ),
            )
        raise


if __name__ == "__main__":
    main()
