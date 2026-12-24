
import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
import torch
import ultralytics

from visionguard.detection import PPEDetectionService
from visionguard.visualization import draw_detections


ROOT = Path(__file__).resolve().parents[1]

SOURCE = ROOT / "assets" / "video_test" / "worker_video.mp4"

REPORT_DIR = ROOT / "reports"

MIB = 1024 ** 2


def measure(values):

    return {
        "mean": round(float(np.mean(values)), 3),
        "p95": round(float(np.percentile(values, 95)), 3),
    }


def process_frames(
    service,
    source,
    imgsz,
    conf,
    frame_limit,
):

    cap = cv2.VideoCapture(str(source))

    inference_times = []
    service_times = []
    pipeline_times = []

    try:

        if not cap.isOpened():
            raise RuntimeError(f"Cannot open video: {source}")

        for index in range(frame_limit):

            start = perf_counter()

            success, frame = cap.read()

            if not success:
                raise RuntimeError(
                    f"Video ended after {index} frames. "
                    f"Expected {frame_limit} frames."
                )

            result = service.detect(
                frame,
                imgsz=imgsz,
                conf=conf,
            )

            draw_detections(frame, result)

            pipeline_ms = (
                perf_counter() - start
            ) * 1000

            pipeline_times.append(pipeline_ms)

            service_times.append(
                result.timings.service_ms
            )

            if result.timings.inference_ms is None:
                raise RuntimeError(
                    "Inference timing is unavailable"
                )

            inference_times.append(
                result.timings.inference_ms
            )

    finally:

        cap.release()

    return {
        "inference": inference_times,
        "service": service_times,
        "pipeline": pipeline_times,
    }


def main():

    parser = argparse.ArgumentParser(
        description="VisionGuard AI performance benchmark"
    )

    parser.add_argument(
        "--imgsz",
        type=int,
        choices=[640, 960],
        required=True,
    )

    parser.add_argument(
        "--source",
        type=Path,
        default=SOURCE,
    )

    parser.add_argument(
        "--warmup",
        type=int,
        default=20,
    )

    parser.add_argument(
        "--frames",
        type=int,
        default=150,
    )

    parser.add_argument(
        "--repeats",
        type=int,
        default=3,
    )

    parser.add_argument(
        "--conf",
        type=float,
        default=0.25,
    )

    args = parser.parse_args()

    if min(args.warmup, args.frames, args.repeats) <= 0:
        raise ValueError(
            "Warm-up, frames and repeats must be positive"
        )

    if not args.source.is_file():
        raise FileNotFoundError(args.source)

    print("\n=== VISIONGUARD AI: BENCHMARK ===")

    print(f"Resolution: {args.imgsz} x {args.imgsz}")
    print(f"Warm-up frames: {args.warmup}")
    print(f"Measured frames per run: {args.frames}")
    print(f"Repetitions: {args.repeats}")

    service = PPEDetectionService()

    device = service.device

    print("\nWarming up GPU inference...")

    process_frames(
        service,
        args.source,
        args.imgsz,
        args.conf,
        args.warmup,
    )

    torch.cuda.synchronize(device)

    baseline_allocated = (
        torch.cuda.memory_allocated(device) / MIB
    )

    torch.cuda.reset_peak_memory_stats(device)

    all_inference = []
    all_service = []
    all_pipeline = []

    runs = []

    for run_index in range(args.repeats):

        print(f"\nRunning benchmark {run_index + 1}...")

        samples = process_frames(
            service,
            args.source,
            args.imgsz,
            args.conf,
            args.frames,
        )

        all_inference.extend(samples["inference"])
        all_service.extend(samples["service"])
        all_pipeline.extend(samples["pipeline"])

        pipeline_fps = (
            len(samples["pipeline"]) * 1000
            / sum(samples["pipeline"])
        )

        run_result = {
            "run": run_index + 1,
            "frames": args.frames,
            "pipeline_fps": round(pipeline_fps, 3),
            "inference_ms": measure(samples["inference"]),
            "service_ms": measure(samples["service"]),
        }

        runs.append(run_result)

        print(f"Pipeline FPS: {pipeline_fps:.2f}")

        print(
            f"Mean inference: "
            f"{np.mean(samples['inference']):.2f} ms"
        )

    torch.cuda.synchronize(device)

    peak_allocated = (
        torch.cuda.max_memory_allocated(device) / MIB
    )

    peak_reserved = (
        torch.cuda.max_memory_reserved(device) / MIB
    )

    with args.source.open("rb") as file:
        source_hash = hashlib.file_digest(
            file,
            "sha256"
        ).hexdigest()

    summary = {
        "model": service.model_path.name,
        "gpu": torch.cuda.get_device_name(
            service.device_index
        ),
        "pytorch": torch.__version__,
        "ultralytics": ultralytics.__version__,
        "opencv": cv2.__version__,
        "source": args.source.name,
        "source_sha256": source_hash,
        "imgsz": args.imgsz,
        "confidence_threshold": args.conf,
        "warmup_frames": args.warmup,
        "repeats": args.repeats,
        "total_measured_frames": len(all_pipeline),

        "inference_ms": measure(all_inference),
        "service_ms": measure(all_service),
        "pipeline_ms": measure(all_pipeline),

        "pipeline_fps": round(
            len(all_pipeline) * 1000
            / sum(all_pipeline),
            3,
        ),

        "gpu_memory_mib": {
            "baseline_allocated": round(
                baseline_allocated,
                3
            ),
            "peak_allocated": round(
                peak_allocated,
                3
            ),
            "peak_reserved": round(
                peak_reserved,
                3
            ),
        },

        "runs": runs,
    }

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path = REPORT_DIR / (
        f"day3_benchmark_{args.imgsz}.json"
    )

    report_path.write_text(
        json.dumps(summary, indent=4),
        encoding="utf-8",
    )

    print("\n=== BENCHMARK SUMMARY ===")

    print(json.dumps(summary, indent=4))

    print(f"\nReport saved: {report_path}")

    print("\n=== BENCHMARK COMPLETED ===")


if __name__ == "__main__":
    main()
