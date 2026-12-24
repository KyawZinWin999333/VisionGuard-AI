
import argparse
import math
from pathlib import Path
from time import perf_counter

import cv2

from visionguard.detection import PPEDetectionService
from visionguard.visualization import draw_detections


ROOT = Path(__file__).resolve().parents[1]

DEFAULT_SOURCE = (
    ROOT / "assets" / "video_test" / "w3.mp4"
)

OUTPUT_DIR = (
    ROOT / "runs" / "detect" / "day3_video_predictions"
)


def main():
    parser = argparse.ArgumentParser(
        description="VisionGuard AI video detection"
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
        "--conf",
        type=float,
        default=0.25,
    )

    parser.add_argument(
        "--max-frames",
        type=int,
        default=None,
    )

    args = parser.parse_args()

    source = args.source.resolve()

    if not source.is_file():
        raise FileNotFoundError(source)

    if args.max_frames is not None and args.max_frames <= 0:
        raise ValueError("Maximum frames must be greater than zero")

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    suffix = (
        f"_{args.max_frames}frames"
        if args.max_frames is not None
        else ""
    )

    output_path = OUTPUT_DIR / (
        f"{source.stem}_{args.imgsz}{suffix}_annotated.mp4"
    )

    if output_path.resolve() == source:
        raise RuntimeError("Cannot overwrite source video")

    print("\n=== VISIONGUARD AI: VIDEO DETECTION ===")

    # Open the input video
    cap = cv2.VideoCapture(str(source))

    writer = None
    frame_count = 0
    inference_total = 0.0
    inference_samples = 0

    try:
        if not cap.isOpened():
            raise RuntimeError("Cannot open video")

        source_fps = cap.get(cv2.CAP_PROP_FPS)

        if not math.isfinite(source_fps) or source_fps <= 0:
            raise RuntimeError("Invalid source video frame rate")

        print(f"Source: {source.name}")
        print(f"Source FPS: {source_fps:.2f}")
        print(f"Inference size: {args.imgsz}")

        # Load the model only once
        service = PPEDetectionService()

        print("\nProcessing video frames...")

        start = perf_counter()

        while True:

            if (
                args.max_frames is not None
                and frame_count >= args.max_frames
            ):
                break

            success, frame = cap.read()

            if not success:
                break

            # Initialize the writer using actual frame dimensions
            if writer is None:
                height, width = frame.shape[:2]

                print(f"Video resolution: {width} x {height}")

                fourcc = cv2.VideoWriter_fourcc(*"mp4v")

                writer = cv2.VideoWriter(
                    str(output_path),
                    fourcc,
                    source_fps,
                    (width, height),
                )

                if not writer.isOpened():
                    raise RuntimeError("Cannot create output video")

            # Run PPE detection
            result = service.detect(
                frame,
                imgsz=args.imgsz,
                conf=args.conf,
            )

            # Draw detections
            annotated = draw_detections(
                frame,
                result,
            )

            # Write the processed frame
            writer.write(annotated)

            frame_count += 1

            if result.timings.inference_ms is not None:
                inference_total += result.timings.inference_ms
                inference_samples += 1

            if frame_count % 30 == 0:
                print(f"Processed {frame_count} frames")

        if frame_count == 0:
            raise RuntimeError("No video frames processed")

    finally:
        cap.release()

        if writer is not None:
            writer.release()

    elapsed = perf_counter() - start

    if not output_path.is_file() or output_path.stat().st_size == 0:
        raise RuntimeError("Output video was not saved")

    # Calculate actual processing throughput
    processing_fps = frame_count / elapsed

    print("\n=== VIDEO DETECTION SUMMARY ===")

    print(f"Frames processed: {frame_count}")
    print(f"Source FPS: {source_fps:.2f}")
    print(f"Processing time: {elapsed:.2f} seconds")
    print(f"Pipeline FPS: {processing_fps:.2f}")

    if inference_samples:
        average_inference = (
            inference_total / inference_samples
        )

        print(
            f"Average inference latency: "
            f"{average_inference:.2f} ms"
        )

    print(f"\nSaved video: {output_path}")

    print("\n=== VIDEO DETECTION COMPLETED ===")


if __name__ == "__main__":
    main()
