
import argparse
import json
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

REPORT_DIR = ROOT / "reports"

WINDOW_NAME = "VisionGuard AI - Live Worker Monitoring"


def main():

    parser = argparse.ArgumentParser(
        description="VisionGuard AI integrated webcam monitoring"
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

    args = parser.parse_args()

    if args.max_frames <= 0:
        raise ValueError("Maximum frames must be positive")

    print("\n=== VISIONGUARD AI: LIVE PPE MONITORING ===")

    detector = PPEDetectionService()
    tracker = PersonTrackingService()
    associator = PPEAssociationService()

    cap = cv2.VideoCapture(args.camera)

    frame_count = 0
    worker_observations = 0

    track_ids = set()

    helmet_counts = Counter()
    vest_counts = Counter()

    unassigned_reasons = Counter()

    try:

        if not cap.isOpened():
            raise RuntimeError("Cannot open webcam")

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

        cv2.namedWindow(
            WINDOW_NAME,
            cv2.WINDOW_NORMAL,
        )

        print("Live monitoring started")
        print("Press Q or ESC to exit")

        start = perf_counter()

        while frame_count < args.max_frames:

            success, frame = cap.read()

            if not success:
                print("Cannot read camera frame")
                break

            if frame_count == 0:

                height, width = frame.shape[:2]

                print(
                    f"Camera resolution: {width} x {height}"
                )

            # Step 1: AI detection
            result = detector.detect(
                frame,
                imgsz=args.imgsz,
                conf=0.10,
            )

            # Step 2: Person tracking
            tracks = tracker.update(result)

            # Step 3: Worker-level PPE association
            observations = associator.associate(
                result,
                tracks,
            )

            # Step 4: Visualization
            annotated = draw_tracked_detections(
                frame,
                result,
                tracks,
            )

            monitored = draw_observation_panel(
                annotated,
                observations,
            )

            cv2.imshow(
                WINDOW_NAME,
                monitored,
            )

            key = cv2.waitKey(1) & 0xFF

            frame_count += 1

            # Step 5: Collect observation statistics
            for worker in observations.workers:

                track_ids.add(worker.track_id)

                worker_observations += 1

                helmet_counts[worker.helmet.status] += 1

                vest_counts[worker.vest.status] += 1

            for item in observations.unassigned:

                unassigned_reasons[item.reason] += 1

            if key in (ord("q"), ord("Q"), 27):
                break

            try:

                if cv2.getWindowProperty(
                    WINDOW_NAME,
                    cv2.WND_PROP_VISIBLE,
                ) < 1:
                    break

            except cv2.error:
                break

        elapsed = perf_counter() - start

    finally:

        cap.release()
        cv2.destroyAllWindows()

    if frame_count == 0:
        raise RuntimeError("No webcam frames processed")

    summary = {
        "source": f"webcam_{args.camera}",
        "model": detector.model_path.name,
        "inference_size": args.imgsz,

        "camera_width": width,
        "camera_height": height,

        "frames_processed": frame_count,

        "monitoring_seconds": round(elapsed, 3),

        "pipeline_fps": round(
            frame_count / elapsed,
            3,
        ),

        "unique_tracking_ids": len(track_ids),

        "worker_frame_observations": worker_observations,

        "helmet_observations": dict(helmet_counts),
        "vest_observations": dict(vest_counts),

        "unassigned_ppe_reasons": dict(
            unassigned_reasons
        ),

        "note": (
            "Frame-level evidence only. "
            "No confirmed safety violations."
        ),
    }

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path = REPORT_DIR / (
        f"day3_live_monitor_{args.imgsz}.json"
    )

    report_path.write_text(
        json.dumps(summary, indent=4),
        encoding="utf-8",
    )

    print("\n=== LIVE MONITORING SUMMARY ===")

    print(json.dumps(summary, indent=4))

    print(f"\nSaved report: {report_path}")

    print("\n=== LIVE MONITORING COMPLETED ===")


if __name__ == "__main__":
    main()
