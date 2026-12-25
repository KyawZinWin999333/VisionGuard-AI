from io import BytesIO
from threading import Lock

import numpy as np

from PIL import (
    Image,
    ImageOps,
    UnidentifiedImageError,
)


MAX_IMAGE_BYTES = 8 * 1024 * 1024

MAX_IMAGE_DIMENSION = 4096

MAX_IMAGE_PIXELS = 4096 * 4096

SUPPORTED_IMAGE_TYPES = {
    "image/jpeg": "JPEG",
    "image/png": "PNG",
}


class ImageValidationError(ValueError):

    def __init__(
        self,
        message: str,
        status_code: int = 422,
    ):

        super().__init__(message)
        self.status_code = status_code


def decode_image(
    data: bytes,
    content_type: str,
) -> np.ndarray:

    expected_format = SUPPORTED_IMAGE_TYPES.get(
        content_type
    )

    if expected_format is None:
        raise ImageValidationError(
            "Only JPEG and PNG images are supported",
            status_code=415,
        )

    if not data:
        raise ImageValidationError(
            "Image file is empty"
        )

    if len(data) > MAX_IMAGE_BYTES:
        raise ImageValidationError(
            "Image exceeds the 8 MiB upload limit",
            status_code=413,
        )

    try:

        with Image.open(BytesIO(data)) as image:

            if image.format != expected_format:
                raise ImageValidationError(
                    "Image content does not match the declared type",
                    status_code=415,
                )

            width, height = image.size

            if (
                width > MAX_IMAGE_DIMENSION
                or height > MAX_IMAGE_DIMENSION
                or width * height > MAX_IMAGE_PIXELS
            ):
                raise ImageValidationError(
                    "Image dimensions exceed the allowed limit",
                    status_code=413,
                )

            if getattr(image, "n_frames", 1) != 1:
                raise ImageValidationError(
                    "Animated images are not supported"
                )

            image.verify()

        with Image.open(BytesIO(data)) as image:

            image = ImageOps.exif_transpose(image)

            rgb = np.asarray(
                image.convert("RGB"),
                dtype=np.uint8,
            )

            # Existing detection service expects BGR.
            frame = np.ascontiguousarray(
                rgb[:, :, ::-1]
            )

        return frame

    except ImageValidationError:
        raise

    except Image.DecompressionBombError:
        raise ImageValidationError(
            "Image dimensions exceed the allowed limit",
            status_code=413,
        ) from None

    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        SyntaxError,
    ):
        raise ImageValidationError(
            "Invalid or corrupted image content"
        ) from None


_detector = None

_detector_lock = Lock()


def get_detector():
    """Load only one GPU model per backend process."""

    global _detector

    with _detector_lock:

        if _detector is None:

            from visionguard.detection import PPEDetectionService

            _detector = PPEDetectionService()

        return _detector


def run_image_detection(
    frame: np.ndarray,
    *,
    inference_size: int,
    confidence: float,
):

    detector = get_detector()

    result = detector.detect(
        frame,
        imgsz=inference_size,
        conf=confidence,
    )

    return detector.model_path.name, result