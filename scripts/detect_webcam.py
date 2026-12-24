
import argparse
from collections import deque
from time import perf_counter

import cv2

from visionguard.detection import PPEDetectionService
from visionguard.visualization import draw_detections


WINDOW_NAME = "VisionGuard AI - Live PPE Detection"


def draw_hud(
    frame,
    fps,
    inference_ms,
    detections,
    imgsz,
):
    """Display live performance information."""

    fps_text = (
        f"Pipeline FPS: {fps:.1f}"
        if fps is not None
        else "Pipeline FPS: measuring..."
    )

    inference_text = (
        f"Inference: {inference_ms:.2f} ms"
        if inference_ms is not None
        else "Inference: unavailable"
    )

    lines = [
        "VisionGuard AI",
        fps_text,
        inference_text,
        f"Detections: {detections}",
        f"Model input: {imgsz} x {imgsz}",
        "Press Q or ESC to exit",
    ]

    cv2.rectangle(
        frame,
        (8, 8),
        (320, 164),
        (25, 25, 25),
        -1,
    )

    for index, line in enumerate(lines):

        color = (
            (80, 255, 80)
            if index == 0
            else (255, 255, 255)
        )

        cv2.putText(
            frame,
            line,
            (18, 30 + index * 24),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            color,
            1,
            cv2.LINE_AA,
        )


def main():

    parser = argparse.ArgumentParser(
        description="VisionGuard AI webcam detection"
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
        "--conf",
        type=float,
        default=0.25,
    )

    parser.add_argument(
        "--width",
        type=int,
        default=1280,
    )

    parser.add_argument(
        "--height",
        type=int,
        default=720,
    )

    parser.add_argument(
        "--max-frames",
        type=int,
        default=None,
    )

    args = parser.parse_args()

    if args.width <= 0 or args.height <= 0:
        raise ValueError("Invalid camera resolution")

    if args.max_frames is not None and args.max_frames <= 0:
        raise ValueError("Maximum frames must be greater than zero")

    print("\n=== VISIONGUARD AI: LIVE WEBCAM ===")

    # Load AI model only once
    service = PPEDetectionService()

    print("Model loaded successfully")

    # Open laptop camera
    cap = cv2.VideoCapture(args.camera)

    frame_count = 0

    inference_total = 0.0
    inference_samples = 0

    recent_times = deque(maxlen=30)

    rolling_fps = None

    try:

        if not cap.isOpened():
            raise RuntimeError("Cannot open webcam")

        # Request camera resolution
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)

        cv2.namedWindow(
            WINDOW_NAME,
            cv2.WINDOW_NORMAL,
        )

        print(f"\nCamera index: {args.camera}")
        print("Webcam started")
        print("Press Q or ESC to exit")

        start = perf_counter()

        while True:

            loop_start = perf_counter()

            success, frame = cap.read()

            if not success:
                print("Failed to read camera frame")
                break

            if frame_count == 0:
                height, width = frame.shape[:2]
                print(f"Actual camera resolution: {width} x {height}")

            # Run PPE detection
            result = service.detect(
                frame,
                imgsz=args.imgsz,
                conf=args.conf,
            )

            # Draw bounding boxes
            annotated = draw_detections(
                frame,
                result,
            )

            inference_ms = result.timings.inference_ms

            # Display performance information
            draw_hud(
                annotated,
                rolling_fps,
                inference_ms,
                len(result.detections),
                args.imgsz,
            )

            cv2.imshow(
                WINDOW_NAME,
                annotated,
            )

            key = cv2.waitKey(1) & 0xFF

            # Collect actual timing measurements
            frame_count += 1

            if inference_ms is not None:
                inference_total += inference_ms
                inference_samples += 1

            frame_elapsed = perf_counter() - loop_start

            recent_times.append(frame_elapsed)

            rolling_fps = (
                len(recent_times) / sum(recent_times)
            )

            if key in (ord("q"), ord("Q"), 27):
                break

            if (
                args.max_frames is not None
                and frame_count >= args.max_frames
            ):
                break

            # Handle closing the preview window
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

    print("\n=== WEBCAM PERFORMANCE SUMMARY ===")

    print(f"Frames processed: {frame_count}")
    print(f"Monitoring time: {elapsed:.2f} seconds")

    print(
        f"Average pipeline FPS: "
        f"{frame_count / elapsed:.2f}"
    )

    if rolling_fps is not None:
        print(f"Final rolling FPS: {rolling_fps:.2f}")

    if inference_samples:
        print(
            f"Average inference latency: "
            f"{inference_total / inference_samples:.2f} ms"
        )

    print("\n=== WEBCAM DETECTION COMPLETED ===")


if __name__ == "__main__":
    main()
