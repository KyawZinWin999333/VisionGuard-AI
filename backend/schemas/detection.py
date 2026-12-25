from pydantic import BaseModel, ConfigDict


class DetectionRead(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    class_id: int
    class_name: str
    confidence: float

    bbox: tuple[float, float, float, float]


class InferenceTimingsRead(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    preprocess_ms: float | None
    inference_ms: float | None
    postprocess_ms: float | None
    service_ms: float


class ImageDetectionResponse(BaseModel):

    model_file: str
    inference_size: int
    confidence_threshold: float

    width: int
    height: int

    detection_count: int
    detections: list[DetectionRead]

    timings: InferenceTimingsRead

    temporal_incident_created: bool = False

    note: str