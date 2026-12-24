import json
import hashlib
from pathlib import Path

import torch
from ultralytics import YOLO


ROOT = Path(__file__).resolve().parents[1]

MODEL_PATH = (
    ROOT / "runs" / "detect"
    / "ppe_v1_full" / "weights" / "best.pt"
)

DATA_YAML = (
    ROOT / "data" / "processed"
    / "construction-ppe-v1" / "data.yaml"
)

REPORTS = ROOT / "reports"


def main():

    print("\n=== VISIONGUARD AI: TEST EVALUATION ===")

    if not MODEL_PATH.exists():
        raise FileNotFoundError(MODEL_PATH)

    print(f"Model: {MODEL_PATH}")
    print(f"GPU: {torch.cuda.get_device_name(0)}")

    model = YOLO(str(MODEL_PATH))

    metrics = model.val(
        data=str(DATA_YAML),
        split="test",
        imgsz=640,
        batch=8,
        device=0,
        workers=0,
        plots=True,
        verbose=True,
        project=str(ROOT / "runs" / "detect"),
        name="ppe_v1_test",
        exist_ok=False
    )

    class_results = {}

    for i, class_id in enumerate(metrics.box.ap_class_index):

        p, r, ap50, ap = metrics.box.class_result(i)

        class_results[model.names[int(class_id)]] = {
            "precision": float(p),
            "recall": float(r),
            "mAP50": float(ap50),
            "mAP50_95": float(ap)
        }

    with MODEL_PATH.open("rb") as f:
        model_hash = hashlib.file_digest(f, "sha256").hexdigest()

    report = {
        "model": str(MODEL_PATH.relative_to(ROOT)),
        "model_sha256": model_hash,
        "evaluation_split": "test",
        "precision": float(metrics.box.mp),
        "recall": float(metrics.box.mr),
        "mAP50": float(metrics.box.map50),
        "mAP50_95": float(metrics.box.map),
        "class_results": class_results
    }

    REPORTS.mkdir(exist_ok=True)

    report_path = REPORTS / "test_evaluation.json"

    with report_path.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print("\n=== FINAL TEST RESULTS ===")
    print(f"Precision: {metrics.box.mp:.4f}")
    print(f"Recall: {metrics.box.mr:.4f}")
    print(f"mAP@50: {metrics.box.map50:.4f}")
    print(f"mAP@50-95: {metrics.box.map:.4f}")

    print(f"\nReport saved: {report_path}")
    print("TEST EVALUATION COMPLETED")


if __name__ == "__main__":
    main()