
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from time import perf_counter

import numpy as np
import torch
from ultralytics import YOLO


ROOT = Path(__file__).resolve().parents[1]

DEFAULT_MODEL = ROOT / "models" / "ppe_v2a_960_best.pt"

EXPECTED_CLASSES = {
    0: "Person",
    1: "helmet",
    2: "vest",
    3: "no_helmet",
    4: "no_vest",
}


@dataclass(frozen=True, slots=True)
class Detection:
    class_id: int
    class_name: str
    confidence: float
    bbox: tuple[float, float, float, float]


@dataclass(frozen=True, slots=True)
class InferenceTimings:
    preprocess_ms: float | None
    inference_ms: float | None
    postprocess_ms: float | None
    service_ms: float


@dataclass(frozen=True, slots=True)
class DetectionResult:
    width: int
    height: int
    detections: tuple[Detection, ...]
    timings: InferenceTimings


class PPEDetectionService:
    """Reusable GPU-based PPE detection engine."""

    def __init__(
        self,
        model_path: str | Path = DEFAULT_MODEL,
        device_index: int = 0,
    ):
        self.model_path = Path(model_path)

        if not self.model_path.is_file():
            raise FileNotFoundError(self.model_path)

        if not torch.cuda.is_available():
            raise RuntimeError("CUDA is not available")

        if not 0 <= device_index < torch.cuda.device_count():
            raise ValueError("Invalid CUDA device index")

        self.device_index = device_index
        self.device = torch.device(f"cuda:{device_index}")
        self._lock = Lock()

        # Load the model only once
        self._model = YOLO(str(self.model_path))
        self._model.to(self.device)

        if self._model.task != "detect":
            raise RuntimeError("Expected a detection model")

        if self._model.names != EXPECTED_CLASSES:
            raise RuntimeError("Unexpected model class mapping")

    def detect(
        self,
        frame: np.ndarray,
        *,
        imgsz: int = 960,
        conf: float = 0.25,
    ) -> DetectionResult:
        """Run PPE detection on a single BGR image frame."""

        if not isinstance(frame, np.ndarray):
            raise TypeError("Frame must be a NumPy array")

        if frame.size == 0:
            raise ValueError("Frame cannot be empty")

        if frame.ndim != 3 or frame.shape[2] != 3:
            raise ValueError("Expected a three-channel BGR frame")

        if frame.dtype != np.uint8:
            raise ValueError("Frame must have uint8 data type")

        if imgsz not in (640, 960):
            raise ValueError("Supported resolutions: 640 and 960")

        if not 0.0 <= conf <= 1.0:
            raise ValueError("Confidence must be between 0 and 1")

        height, width = frame.shape[:2]

        detections = []

        # Avoid concurrent access to the same YOLO instance
        with self._lock:
            torch.cuda.synchronize(self.device)
            start = perf_counter()

            results = self._model.predict(
                source=np.ascontiguousarray(frame),
                imgsz=imgsz,
                conf=conf,
                device=self.device_index,
                rect=False,
                save=False,
                verbose=False,
            )

            result = results[0]

            if result.boxes is not None:
                boxes = result.boxes.cpu()

                for bbox, confidence, class_id in zip(
                    boxes.xyxy.tolist(),
                    boxes.conf.tolist(),
                    boxes.cls.tolist(),
                ):
                    class_id = int(class_id)

                    detections.append(
                        Detection(
                            class_id=class_id,
                            class_name=EXPECTED_CLASSES[class_id],
                            confidence=float(confidence),
                            bbox=tuple(float(v) for v in bbox),
                        )
                    )

            torch.cuda.synchronize(self.device)
            service_ms = (perf_counter() - start) * 1000

            timings = InferenceTimings(
                preprocess_ms=result.speed.get("preprocess"),
                inference_ms=result.speed.get("inference"),
                postprocess_ms=result.speed.get("postprocess"),
                service_ms=service_ms,
            )

        return DetectionResult(
            width=width,
            height=height,
            detections=tuple(detections),
            timings=timings,
        )
