import argparse
import json
import platform
import subprocess
import sys
from pathlib import Path

import torch
import ultralytics
from ultralytics import YOLO, settings


ROOT = Path(__file__).resolve().parents[1]

DATA_YAML = (
    ROOT / "data" / "processed"
    / "construction-ppe-v1" / "data.yaml"
)


def find_pretrained_weights():

    candidates = [
        ROOT / "yolo11n.pt",
        ROOT / "models" / "yolo11n.pt",
        Path(settings.get("weights_dir", ".")) / "yolo11n.pt",
    ]

    models_dir = ROOT / "models"

    if models_dir.exists():
        candidates.extend(models_dir.rglob("yolo11n.pt"))

    for path in candidates:
        if path.is_file():
            return str(path.resolve())

    return "yolo11n.pt"


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--mode",
        choices=["smoke", "full"],
        default="smoke"
    )

    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--workers", type=int, default=0)

    args = parser.parse_args()

    if not DATA_YAML.exists():
        raise FileNotFoundError(DATA_YAML)

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU is unavailable")

    epochs = 1 if args.mode == "smoke" else args.epochs

    run_name = f"ppe_v1_{args.mode}"

    gpu_name = torch.cuda.get_device_name(0)
    weights = find_pretrained_weights()

    print("\n=== VISIONGUARD AI TRAINING ===")
    print(f"Mode: {args.mode}")
    print(f"GPU: {gpu_name}")
    print(f"Model: {weights}")
    print(f"Dataset: {DATA_YAML}")
    print(f"Epochs: {epochs}")
    print(f"Batch: {args.batch}")
    print(f"PyTorch: {torch.__version__}")
    print(f"CUDA: {torch.version.cuda}")

    model = YOLO(weights)

    training_config = {
        "data": str(DATA_YAML),
        "epochs": epochs,
        "imgsz": 640,
        "batch": args.batch,
        "device": 0,
        "workers": args.workers,
        "optimizer": "AdamW",
        "lr0": 0.001,
        "lrf": 0.01,
        "seed": 42,
        "deterministic": True,
        "amp": True,
        "cache": False,
        "patience": 15,
        "close_mosaic": 0 if args.mode == "smoke" else 10,
        "project": str(ROOT / "runs" / "detect"),
        "name": run_name,
        "exist_ok": False,
        "save": True,
        "save_period": -1 if args.mode == "smoke" else 10,
        "plots": True,
        "val": True,
        "verbose": True,
    }

    model.train(**training_config)

    run_dir = Path(model.trainer.save_dir)

    metadata = {
        "mode": args.mode,
        "python": platform.python_version(),
        "pytorch": torch.__version__,
        "ultralytics": ultralytics.__version__,
        "cuda": torch.version.cuda,
        "gpu": gpu_name,
        "training_config": training_config,
        "pretrained_weights": weights,
    }

    with (run_dir / "training_metadata.json").open(
        "w", encoding="utf-8"
    ) as f:
        json.dump(metadata, f, indent=2)

    environment = subprocess.check_output(
        [sys.executable, "-m", "pip", "freeze"],
        text=True
    )

    (run_dir / "environment.txt").write_text(
        environment,
        encoding="utf-8"
    )

    print("\n=== TRAINING COMPLETED ===")
    print(f"Results directory: {run_dir}")

    for filename in (
        "weights/best.pt",
        "weights/last.pt",
        "results.csv",
    ):
        path = run_dir / filename
        print(f"{filename}: {'Saved' if path.exists() else 'Missing'}")


if __name__ == "__main__":
    main()