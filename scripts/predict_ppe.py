import hashlib
import json
from collections import Counter
from pathlib import Path

from PIL import Image, ImageOps
from ultralytics import YOLO


ROOT = Path(__file__).resolve().parents[1]

MODEL = (
    ROOT / "runs" / "detect"
    / "ppe_v1_full" / "weights" / "best.pt"
)

SOURCE = ROOT / "assets" / "ppe_test"

audit = json.loads(
    (ROOT / "reports" / "dataset_audit.json").read_text(
        encoding="utf-8"
    )
)


def main():

    images = sorted(
        p for p in SOURCE.iterdir()
        if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")
    )

    approved = []

    # Check external samples against the original dataset
    for path in images:

        with path.open("rb") as f:
            sha256 = hashlib.file_digest(f, "sha256").hexdigest()

        with Image.open(path) as image:

            gray = ImageOps.exif_transpose(image).convert("L")
            gray = gray.resize((9, 8), Image.Resampling.LANCZOS)

            pixels = list(gray.tobytes())

            dhash = 0

            for row in range(8):
                for col in range(8):
                    i = row * 9 + col
                    dhash = (dhash << 1) | int(
                        pixels[i] > pixels[i + 1]
                    )

        match = any(
            sha256 == record["sha256"]
            or (dhash ^ record["dhash"]).bit_count() <= 5
            for record in audit["images"]
        )

        if match:
            print(f"Skipping potential dataset duplicate: {path.name}")
        else:
            approved.append(str(path))

    if not approved:
        raise RuntimeError("No suitable external images found")

    model = YOLO(str(MODEL))

    results = model.predict(
        source=approved,
        imgsz=640,
        conf=0.25,
        device=0,
        save=True,
        save_txt=True,
        save_conf=True,
        project=str(ROOT / "runs" / "detect"),
        name="ppe_v1_predictions",
        exist_ok=False
    )

    print("\n=== DETECTION RESULTS ===")

    for result in results:

        counts = Counter()

        print(f"\nImage: {Path(result.path).name}")

        for box in result.boxes:

            class_id = int(box.cls.item())
            confidence = float(box.conf.item())

            label = result.names[class_id]

            counts[label] += 1

            print(f"{label}: {confidence:.2%}")

        print(f"Total detections: {dict(counts)}")

    print(f"\nPredictions saved to: {results[0].save_dir}")


if __name__ == "__main__":
    main()