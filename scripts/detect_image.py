
import argparse
from collections import Counter
from pathlib import Path

import cv2

from visionguard.detection import PPEDetectionService
from visionguard.visualization import draw_detections


ROOT = Path(__file__).resolve().parents[1]

DEFAULT_SOURCE = ROOT / "assets" / "ppe_test" / "worker_01.jpg"

OUTPUT_DIR = ROOT / "runs" / "detect" / "day3_image_predictions"


def main():
    parser = argparse.ArgumentParser(
        description="VisionGuard AI image detection"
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

    args = parser.parse_args()

    source = args.source.resolve()

    print("\n=== VISIONGUARD AI: IMAGE DETECTION ===")

    if not source.is_file():
        raise FileNotFoundError(source)

    # Step 1: Read the image
    frame = cv2.imread(str(source))

    if frame is None:
        raise RuntimeError(f"Cannot read image: {source}")

    print(f"Source: {source.name}")
    print(f"Resolution: {frame.shape[1]} x {frame.shape[0]}")
    print(f"Inference size: {args.imgsz}")
    print(f"Confidence threshold: {args.conf}")

    # Step 2: Initialize the detector
    service = PPEDetectionService()

    # Step 3: Run inference
    result = service.detect(
        frame,
        imgsz=args.imgsz,
        conf=args.conf,
    )

    # Step 4: Draw bounding boxes
    annotated = draw_detections(frame, result)

    # Step 5: Prepare the output location
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = OUTPUT_DIR / (
        f"{source.stem}_{args.imgsz}_annotated.jpg"
    )

    if output_path.resolve() == source:
        raise RuntimeError("Cannot overwrite the source image")

    # Step 6: Save the annotated image
    success = cv2.imwrite(
        str(output_path),
        annotated,
    )

    if not success:
        raise RuntimeError("Failed to save annotated image")

    # Step 7: Print detection summary
    counts = Counter(
        detection.class_name
        for detection in result.detections
    )

    print("\n=== DETECTION SUMMARY ===")

    print(f"Total detections: {len(result.detections)}")

    for class_name, count in sorted(counts.items()):
        print(f"{class_name}: {count}")

    print(
        f"\nInference latency: "
        f"{result.timings.inference_ms:.2f} ms"
        if result.timings.inference_ms is not None
        else "\nInference latency: unavailable"
    )

    print(
        f"Service latency: "
        f"{result.timings.service_ms:.2f} ms"
    )

    print(f"\nSaved image: {output_path}")

    print("\n=== IMAGE DETECTION COMPLETED ===")


if __name__ == "__main__":
    main()
