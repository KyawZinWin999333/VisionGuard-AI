
from pathlib import Path

import torch
import ultralytics
from ultralytics import YOLO


ROOT = Path(__file__).resolve().parents[1]

MODEL_PATH = ROOT / "models" / "ppe_v2a_960_best.pt"
SOURCE_DIR = ROOT / "assets" / "ppe_test"

EXPECTED_CLASSES = {
    0: "Person",
    1: "helmet",
    2: "vest",
    3: "no_helmet",
    4: "no_vest",
}


def main():
    print("\n=== VISIONGUARD AI: MODEL VERIFICATION ===")

    # 1. Verify model file
    if not MODEL_PATH.is_file():
        raise FileNotFoundError(MODEL_PATH)

    print(f"\nModel: {MODEL_PATH.name}")
    print(f"PyTorch: {torch.__version__}")
    print(f"Ultralytics: {ultralytics.__version__}")

    # 2. Verify GPU availability
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available")

    print(f"CUDA: {torch.cuda.is_available()}")
    print(f"GPU: {torch.cuda.get_device_name(0)}")

    # 3. Load the official V2-A model
    print("\nLoading V2-A model...")

    model = YOLO(str(MODEL_PATH))
    model.to("cuda:0")

    print("Model loaded successfully")
    print(f"Model task: {model.task}")

    if model.task != "detect":
        raise RuntimeError("Expected an object detection model")

    # 4. Validate class mapping
    print("\n=== CLASS MAPPING ===")

    for class_id, class_name in model.names.items():
        print(f"{class_id}: {class_name}")

    if model.names != EXPECTED_CLASSES:
        raise RuntimeError(
            f"Unexpected class mapping: {model.names}"
        )

    print("Class mapping: PASSED")

    # 5. Select an existing sample image
    images = sorted(
        path for path in SOURCE_DIR.iterdir()
        if path.is_file()
        and path.suffix.lower() in (
            ".jpg", ".jpeg", ".png", ".webp"
        )
    )

    if not images:
        raise RuntimeError("No test images found")

    image_path = images[0]

    print(f"\nTest image: {image_path.name}")

    # 6. Perform actual GPU inference
    print("\nRunning GPU inference...")

    results = model.predict(
        source=str(image_path),
        imgsz=960,
        conf=0.25,
        device=0,
        rect=False,
        save=False,
        verbose=True,
    )

    torch.cuda.synchronize()

    result = results[0]

    # 7. Verify model device
    device = next(model.model.parameters()).device

    print(f"\nActual model device: {device}")

    if device.type != "cuda":
        raise RuntimeError("Model is not running on CUDA")

    # 8. Display detection results
    print("\n=== DETECTION RESULTS ===")

    print(f"Total detections: {len(result.boxes)}")

    for box in result.boxes:
        class_id = int(box.cls.item())
        confidence = float(box.conf.item())

        print(
            f"Class: {result.names[class_id]} | "
            f"Confidence: {confidence:.2%}"
        )

    # 9. Display reported inference timings
    print("\n=== REPORTED TIMINGS ===")

    for stage, milliseconds in result.speed.items():
        if milliseconds is not None:
            print(f"{stage}: {milliseconds:.2f} ms")

    print("\n=== VERIFICATION PASSED ===")


if __name__ == "__main__":
    main()
