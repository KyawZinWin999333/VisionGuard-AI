
import argparse
import json
import math
from collections import Counter
from pathlib import Path
from time import perf_counter

import cv2

from visionguard.detection import PPEDetectionService
from visionguard.tracking import PersonTrackingService
from visionguard.association import PPEAssociationService

from visionguard.tracking_visualization import (
    draw_tracked_detections,
)

from visionguard.association_visualization import (
    draw_observation_panel,
)


ROOT = Path(__file__).resolve().parents[1]

DEFAULT_SOURCE = (
    ROOT / "assets" / "video_test" / "worker_video.mp4"
)

OUTPUT_DIR = (
    ROOT / "runs" / "detect" / "day3_monitoring"
)

REPORT_DIR = ROOT / "reports"


def main():

    parser = argparse.ArgumentParser(
        description="VisionGuard AI integrated PPE monitoring"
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

    args = parser.parse_args()

    if not args.source.is_file():
        raise FileNotFoundError(args.source)

    if args.max_frames <= 0:
        raise ValueError("Maximum frames must be positive")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    output_path = OUTPUT_DIR / (
        f"{args.source.stem}_{args.imgsz}_monitored.mp4"
    )

    report_path = REPORT_DIR / (
        f"day3_association_{args.source.stem}_{args.imgsz}.json"
    )

    if output_path.resolve() == args.source.resolve():
        raise RuntimeError("Cannot overwrite source video")

    print("\n=== VISIONGUARD AI: PPE MONITORING ===")

    # Load independent services
    detector = PPEDetectionService()
    tracker = PersonTrackingService()
    associator = PPEAssociationService()

    cap = cv2.VideoCapture(str(args.source))

    writer = None

    frame_count = 0
    worker_observations = 0

    track_ids = set()

    helmet_counts = Counter()
    vest_counts = Counter()
    unassigned_reasons = Counter()

    try:

        if not cap.isOpened():
            raise RuntimeError("Cannot open source video")

        source_fps = cap.get(cv2.CAP_PROP_FPS)

        if not math.isfinite(source_fps) or source_fps <= 0:
            raise RuntimeError("Invalid video frame rate")

        print(f"Source: {args.source.name}")
        print(f"Source FPS: {source_fps:.2f}")
        print(f"Inference size: {args.imgsz}")

        start = perf_counter()

        while frame_count < args.max_frames:

            success, frame = cap.read()

            if not success:
                break

            # 1. Detect all PPE classes
            result = detector.detect(
                frame,
                imgsz=args.imgsz,
                conf=0.10,
            )

            # 2. Track people
            tracks = tracker.update(result)

            # 3. Associate PPE evidence
            observations = associator.associate(
                result,
                tracks,
            )

            # 4. Draw tracked objects
            annotated = draw_tracked_detections(
                frame,
                result,
                tracks,
                display_conf=0.25,
            )

            # 5. Add worker evidence panel
            monitored = draw_observation_panel(
                annotated,
                observations,
            )

            # Initialize video writer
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

            # 6. Save monitored frame
            writer.write(monitored)

            frame_count += 1

            # 7. Collect observation statistics
            for worker in observations.workers:

                track_ids.add(worker.track_id)

                worker_observations += 1

                helmet_counts[worker.helmet.status] += 1

                vest_counts[worker.vest.status] += 1

            for item in observations.unassigned:
                unassigned_reasons[item.reason] += 1

            if frame_count % 30 == 0:

                print(
                    f"Frame {frame_count}: "
                    f"{len(tracks)} active tracks, "
                    f"{len(observations.unassigned)} "
                    f"unassigned PPE detections"
                )

        if frame_count == 0:
            raise RuntimeError("No frames processed")

    finally:

        cap.release()

        if writer is not None:
            writer.release()

    elapsed = perf_counter() - start

    if not output_path.is_file() or output_path.stat().st_size == 0:
        raise RuntimeError("Monitoring video was not saved")

    summary = {
        "source": args.source.name,
        "model": detector.model_path.name,
        "inference_size": args.imgsz,
        "frames_processed": frame_count,
        "unique_tracking_ids": len(track_ids),
        "worker_frame_observations": worker_observations,

        "helmet_observations": dict(helmet_counts),
        "vest_observations": dict(vest_counts),

        "unassigned_ppe_reasons": dict(
            unassigned_reasons
        ),

        "pipeline_fps": round(
            frame_count / elapsed,
            3,
        ),

        "note": (
            "Frame-level evidence only. "
            "No confirmed safety violations."
        ),
    }

    report_path.write_text(
        json.dumps(summary, indent=4),
        encoding="utf-8",
    )

    print("\n=== PPE MONITORING SUMMARY ===")

    print(json.dumps(summary, indent=4))

    print(f"\nSaved video: {output_path}")
    print(f"Saved report: {report_path}")

    print("\n=== PPE MONITORING COMPLETED ===")


if __name__ == "__main__":
    main()
