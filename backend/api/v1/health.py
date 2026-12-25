from fastapi import APIRouter, Request


router = APIRouter(tags=["System"])


@router.get("/health")
def health_check(request: Request):
    settings = request.app.state.settings

    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
    }


@router.get("/model")
def model_metadata(request: Request):
    from visionguard.detection import (
        DEFAULT_MODEL,
        EXPECTED_CLASSES,
    )

    settings = request.app.state.settings

    return {
        "architecture": "YOLO11n V2-A",
        "model_file": DEFAULT_MODEL.name,
        "weights_available": DEFAULT_MODEL.is_file(),
        "inference_size": settings.inference_size,
        "supported_inference_sizes": [640, 960],
        "classes": EXPECTED_CLASSES,
        "disclaimer": (
            "Safety decision-support prototype. "
            "Human review is required."
        ),
    }