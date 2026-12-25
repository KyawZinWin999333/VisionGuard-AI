
import argparse
import json
import math

from pathlib import Path
from time import perf_counter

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

DEFAULT_SOURCE = (
    ROOT / "assets" / "video_test" / "worker_video.mp4"
)

OUTPUT_DIR = (
    ROOT / "runs" / "detect" / "day4_monitoring"
)

REPORT_DIR = ROOT / "reports"


def read_media_timestamp(
    cap,
    previous: float | None,
) -> float:
    """Read and validate the current video media timestamp."""

    timestamp = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0

    if not math.isfinite(timestamp) or timestamp < 0:

        raise RuntimeError(
            f"Invalid video media timestamp: {timestamp}"
        )

    if previous is not None and timestamp <= previous:

        raise RuntimeError(
            "Video media timestamps did not advance. "
            f"Previous={previous:.6f}s, "
            f"Current={timestamp:.6f}s. "
            "Cannot make reliable temporal decisions."
        )

    return timestamp


def main():

    parser = argparse.ArgumentParser(
        description=(
            "VisionGuard AI temporal PPE video monitoring"
        )
    )

    parser.add_argument(
        "--source",
        type=Path,
        default=DEFAULT_SOURCE,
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
        default=150,
    )

    parser.add_argument(
        "--persist",
        action="store_true",
        help="Save monitoring sessions and incidents to the database",
    )

    args = parser.parse_args()

    if not args.source.is_file():
        raise FileNotFoundError(args.source)

    if args.max_frames <= 0:
        raise ValueError("Maximum frames must be positive")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    output_path = OUTPUT_DIR / (
        f"{args.source.stem}_{args.imgsz}_compliance.mp4"
    )

    report_path = REPORT_DIR / (
        f"day4_video_monitor_{args.source.stem}_{args.imgsz}.json"
    )

    if output_path.resolve() == args.source.resolve():
        raise RuntimeError("Cannot overwrite source video")

    print("\n=== VISIONGUARD AI: TEMPORAL VIDEO MONITORING ===")

    detector = PPEDetectionService()
    tracker = PersonTrackingService()
    associator = PPEAssociationService()

    engine = TemporalComplianceEngine(
        time_basis=TimeBasis.MEDIA,
    )

    stats = MonitoringStatistics()

    active_before_end = None
    summary = None
    persistence = None

    if args.persist:
        from backend.services.persistence import MonitoringPersistence
        from backend.services.monitoring_failure import finalize_failed_monitoring

        report_path = REPORT_DIR / (
            f"day5_video_{engine.session_id}.json"
        )
        output_path = OUTPUT_DIR / (
            f"day5_{engine.session_id}_compliance.mp4"
        )

        if output_path.resolve() == args.source.resolve():
            raise RuntimeError("Cannot overwrite source video")

        persistence = MonitoringPersistence(
            engine,
            source_type='video',
            source_label=args.source.name,
            model_file=detector.model_path.name,
            inference_size=args.imgsz,
        )

    try:
        cap = cv2.VideoCapture(str(args.source))

        writer = None

        first_media_timestamp = None
        last_media_timestamp = None

        session_end_reason = "frame_limit"

        try:

            if not cap.isOpened():
                raise RuntimeError("Cannot open source video")

            source_fps = cap.get(cv2.CAP_PROP_FPS)

            if not math.isfinite(source_fps) or source_fps <= 0:
                raise RuntimeError("Invalid video frame rate")

            print(f"Source: {args.source.name}")
            print(f"Source FPS: {source_fps:.2f}")
            print(f"Inference size: {args.imgsz}")
            print(f"Session ID: {engine.session_id}")
            print("Time basis: Video media timestamps")

            if persistence is not None:
                persistence.start()

            start = perf_counter()

            while stats.frame_count < args.max_frames:

                success, frame = cap.read()

                if not success:
                    session_end_reason = "capture_read_ended"
                    break

                timestamp = read_media_timestamp(
                    cap,
                    last_media_timestamp,
                )

                # 1. Detect PPE classes.
                result = detector.detect(
                    frame,
                    imgsz=args.imgsz,
                    conf=0.10,
                )

                # 2. Track workers.
                tracks = tracker.update(result)

                # 3. Associate PPE evidence.
                observations = associator.associate(
                    result,
                    tracks,
                )

                # 4. Apply temporal compliance logic.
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

                # 5. Draw tracked objects.
                annotated = draw_tracked_detections(
                    frame,
                    result,
                    tracks,
                    display_conf=0.25,
                )

                # 6. Draw temporal compliance panel.
                monitored = draw_compliance_panel(
                    annotated,
                    observations,
                    compliance,
                )

                # 7. Initialize output writer.
                if writer is None:

                    height, width = monitored.shape[:2]

                    writer = cv2.VideoWriter(
                        str(output_path),
                        cv2.VideoWriter_fourcc(*"mp4v"),
                        source_fps,
                        (width, height),
                    )

                    if not writer.isOpened():
                        raise RuntimeError(
                            "Cannot initialize video writer"
                        )

                writer.write(monitored)

                if first_media_timestamp is None:
                    first_media_timestamp = timestamp

                last_media_timestamp = timestamp

                # 8. Record frame-level and temporal statistics.
                stats.observe(
                    observations,
                    compliance,
                    compliance_seconds,
                )

                # 9. Record incident lifecycle events.
                for incident in compliance.created_incidents:

                    print(
                        f"[INCIDENT RECORDED] "
                        f"Worker #{incident.track_id} | "
                        f"{incident.category.value} | "
                        f"Media time={incident.confirmed_at:.2f}s | "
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
                        f"Media time={timestamp:.2f}s | "
                        f"Workers={len(tracks)} | "
                        f"Active incidents="
                        f"{len(compliance.active_incidents)}"
                    )

        except KeyboardInterrupt:

            session_end_reason = "keyboard_interrupt"

            print("\nMonitoring interrupted by user.")

        finally:

            cap.release()

            if writer is not None:
                writer.release()

            active_before_end = len(engine.active_incidents)

            # Session termination is not confirmed recovery.
            engine.end_session()

        if stats.frame_count == 0:
            raise RuntimeError("No frames processed")

        elapsed = perf_counter() - start

        if (
            not output_path.is_file()
            or output_path.stat().st_size == 0
        ):
            raise RuntimeError("Monitoring video was not saved")

        summary = {
            "source": args.source.name,
            "model": detector.model_path.name,

            "inference_size": args.imgsz,

            "source_fps": source_fps,

            "timestamp_source": "CAP_PROP_POS_MSEC",

            "first_media_timestamp": first_media_timestamp,
            "last_media_timestamp": last_media_timestamp,

            "observed_media_span_seconds": round(
                last_media_timestamp - first_media_timestamp,
                3,
            ),

            "session_end_reason": session_end_reason,

            "processing_seconds": round(elapsed, 3),

            "pipeline_fps": round(
                stats.frame_count / elapsed,
                3,
            ),

            **stats.build_summary(
                engine,
                active_before_end,
            ),
        }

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

        print("\n=== TEMPORAL VIDEO MONITORING SUMMARY ===")

        print(json.dumps(summary, indent=4))

        print(f"\nSaved video: {output_path}")
        print(f"Saved report: {report_path}")

        print("\n=== VIDEO MONITORING COMPLETED ===")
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
