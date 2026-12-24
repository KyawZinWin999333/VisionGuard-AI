
import argparse
import math
from collections import Counter
from pathlib import Path
from time import perf_counter

import cv2

from visionguard.detection import PPEDetectionService
from visionguard.tracking import PersonTrackingService

from visionguard.tracking_visualization import (
    draw_tracked_detections,
)


ROOT = Path(__file__).resolve().parents[1]

DEFAULT_SOURCE = (
    ROOT / "assets" / "video_test" / "worker_video.mp4"
)

OUTPUT_DIR = (
    ROOT / "runs" / "detect" / "day3_tracking"
)


def main():

    parser = argparse.ArgumentParser(
        description="VisionGuard AI worker tracking"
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

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = OUTPUT_DIR / (
        f"{args.source.stem}_{args.imgsz}_tracked.mp4"
    )

    if output_path.resolve() == args.source.resolve():
        raise RuntimeError("Cannot overwrite source video")

    print("\n=== VISIONGUARD AI: WORKER TRACKING ===")

    # Initialize detection and tracking services
    detector = PPEDetectionService()
    tracker = PersonTrackingService()

    cap = cv2.VideoCapture(str(args.source))

    writer = None

    frame_count = 0
    frames_with_tracks = 0
    max_simultaneous_tracks = 0

    track_frame_counts = Counter()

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

            if writer is None:

                height, width = frame.shape[:2]

                print(
                    f"Video resolution: {width} x {height}"
                )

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

            # Retain low-confidence person candidates
            result = detector.detect(
                frame,
                imgsz=args.imgsz,
                conf=0.10,
            )

            # Update the person tracker
            tracks = tracker.update(result)

            # Draw tracked workers and PPE
            annotated = draw_tracked_detections(
                frame,
                result,
                tracks,
                display_conf=0.25,
            )

            writer.write(annotated)

            frame_count += 1

            if tracks:
                frames_with_tracks += 1

            max_simultaneous_tracks = max(
                max_simultaneous_tracks,
                len(tracks),
            )

            for track in tracks:
                track_frame_counts[track.track_id] += 1

            if frame_count == 1 or frame_count % 30 == 0:

                active_ids = sorted(
                    track.track_id for track in tracks
                )

                print(
                    f"Frame {frame_count}: "
                    f"Active IDs {active_ids}"
                )

        if frame_count == 0:
            raise RuntimeError("No frames processed")

    finally:

        cap.release()

        if writer is not None:
            writer.release()

    elapsed = perf_counter() - start

    if not output_path.is_file() or output_path.stat().st_size == 0:
        raise RuntimeError("Tracking video was not saved")

    print("\n=== TRACKING SUMMARY ===")

    print(f"Frames processed: {frame_count}")
    print(f"Frames with tracks: {frames_with_tracks}")

    print(
        f"Unique tracking IDs: "
        f"{len(track_frame_counts)}"
    )

    print(
        f"Maximum simultaneous tracks: "
        f"{max_simultaneous_tracks}"
    )

    print(
        f"Tracking pipeline FPS: "
        f"{frame_count / elapsed:.2f}"
    )

    print("\n=== TRACK ID APPEARANCES ===")

    for track_id, count in sorted(
        track_frame_counts.items()
    ):

        print(f"Worker #{track_id}: {count} frames")

    print(f"\nSaved video: {output_path}")

    print("\n=== WORKER TRACKING COMPLETED ===")


if __name__ == "__main__":
    main()
