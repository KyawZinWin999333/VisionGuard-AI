
import logging

from fastapi import (
    APIRouter,
    File,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from fastapi.routing import APIRoute

from backend.schemas.detection import (
    DetectionRead,
    ImageDetectionResponse,
    InferenceTimingsRead,
)

from backend.services.inference_gate import INFERENCE_SLOT as _inference_slot

from backend.services.image_detection import (
    MAX_IMAGE_BYTES,
    ImageValidationError,
    decode_image,
    run_image_detection,
)


logger = logging.getLogger(__name__)

MAX_REQUEST_BYTES = MAX_IMAGE_BYTES + 64 * 1024



class LimitedUploadRoute(APIRoute):
    """Reject oversized requests before multipart parsing."""

    def get_route_handler(self):

        original_handler = super().get_route_handler()

        async def limited_handler(request: Request):

            content_length = request.headers.get(
                "content-length"
            )

            if content_length is None:
                raise HTTPException(
                    status_code=411,
                    detail="Content-Length header is required",
                )

            try:
                request_size = int(content_length)

                if request_size < 0:
                    raise ValueError

            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid Content-Length header",
                ) from None

            if request_size > MAX_REQUEST_BYTES:
                raise HTTPException(
                    status_code=413,
                    detail="Request exceeds the upload limit",
                )

            return await original_handler(request)

        return limited_handler


router = APIRouter(
    prefix="/detection",
    tags=["Detection"],
    route_class=LimitedUploadRoute,
)


@router.post(
    "/image",
    response_model=ImageDetectionResponse,
    summary="Detect PPE in an uploaded image",
)
def detect_image(
    file: UploadFile = File(...),
    inference_size: int = Query(960),
    confidence: float = Query(
        0.25,
        ge=0.10,
        le=1.0,
    ),
) -> ImageDetectionResponse:

    if inference_size not in (640, 960):
        raise HTTPException(
            status_code=422,
            detail="Supported inference sizes are 640 and 960",
        )

    if not _inference_slot.acquire(blocking=False):
        raise HTTPException(
            status_code=503,
            detail="Detection engine is busy. Try again shortly.",
            headers={"Retry-After": "1"},
        )

    try:

        data = file.file.read(MAX_IMAGE_BYTES + 1)

        try:

            frame = decode_image(
                data,
                file.content_type or "",
            )

        except ImageValidationError as exc:

            raise HTTPException(
                status_code=exc.status_code,
                detail=str(exc),
            ) from None

        try:

            model_file, result = run_image_detection(
                frame,
                inference_size=inference_size,
                confidence=confidence,
            )

        except Exception:

            logger.exception("PPE image inference failed")

            raise HTTPException(
                status_code=503,
                detail="Detection engine is unavailable",
            ) from None

        return ImageDetectionResponse(
            model_file=model_file,
            inference_size=inference_size,
            confidence_threshold=confidence,
            width=result.width,
            height=result.height,
            detection_count=len(result.detections),
            detections=[
                DetectionRead.model_validate(detection)
                for detection in result.detections
            ],
            timings=InferenceTimingsRead.model_validate(
                result.timings
            ),
            temporal_incident_created=False,
            note=(
                "Single-image PPE detection only. "
                "Temporal violations cannot be confirmed "
                "from one image. Human review is required."
            ),
        )

    finally:

        try:
            file.file.close()
        finally:
            _inference_slot.release()
