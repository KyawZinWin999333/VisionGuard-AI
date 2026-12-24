
import json
from dataclasses import asdict
from pathlib import Path

import cv2

from visionguard.detection import PPEDetectionService


ROOT = Path(__file__).resolve().parents[1]

IMAGE_PATH = ROOT / "assets" / "ppe_test" / "worker_01.jpg"


def main():
    print("\n=== PPE DETECTION SERVICE TEST ===")

    # Media loading occurs outside the detection service
    frame = cv2.imread(str(IMAGE_PATH))

    if frame is None:
        raise RuntimeError(f"Cannot read image: {IMAGE_PATH}")

    print(f"Image: {IMAGE_PATH.name}")
    print(f"Resolution: {frame.shape[1]} x {frame.shape[0]}")

    # Initialize the reusable detection service
    service = PPEDetectionService()

    # Perform inference
    result = service.detect(
        frame,
        imgsz=960,
        conf=0.25,
    )

    print(f"\nTotal detections: {len(result.detections)}")

    print("\n=== STRUCTURED DETECTION RESULTS ===")

    print(json.dumps(asdict(result), indent=4))

    print("\n=== SERVICE TEST PASSED ===")


if __name__ == "__main__":
    main()
