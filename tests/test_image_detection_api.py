
from io import BytesIO
from types import SimpleNamespace

import pytest
from PIL import Image
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.api.v1 import detection as detection_api
from backend.services.image_detection import MAX_IMAGE_BYTES


ENDPOINT = "/api/v1/detection/image"


def make_image(
    image_format="JPEG",
    size=(64, 48),
):

    buffer = BytesIO()

    Image.new(
        "RGB",
        size,
        color=(100, 150, 200),
    ).save(buffer, format=image_format)

    return buffer.getvalue()


@pytest.fixture
def client():

    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def fake_inference(monkeypatch):

    calls = []

    def fake_detect(
        frame,
        *,
        inference_size,
        confidence,
    ):

        calls.append(
            (inference_size, confidence)
        )

        height, width = frame.shape[:2]

        result = SimpleNamespace(
            width=width,
            height=height,
            detections=(
                SimpleNamespace(
                    class_id=1,
                    class_name="helmet",
                    confidence=0.95,
                    bbox=(5.0, 5.0, 25.0, 25.0),
                ),
            ),
            timings=SimpleNamespace(
                preprocess_ms=1.0,
                inference_ms=5.0,
                postprocess_ms=1.0,
                service_ms=7.0,
            ),
        )

        return "test_model.pt", result

    monkeypatch.setattr(
        detection_api,
        "run_image_detection",
        fake_detect,
    )

    return calls


@pytest.mark.parametrize(
    "image_format,mime,inference_size",
    [
        ("JPEG", "image/jpeg", 960),
        ("PNG", "image/png", 640),
    ],
)
def test_valid_image(
    client,
    fake_inference,
    image_format,
    mime,
    inference_size,
):

    response = client.post(
        ENDPOINT,
        params={
            "inference_size": inference_size,
            "confidence": 0.25,
        },
        files={
            "file": (
                "test_image",
                make_image(image_format),
                mime,
            )
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["width"] == 64
    assert result["height"] == 48

    assert result["model_file"] == "test_model.pt"
    assert result["inference_size"] == inference_size
    assert result["detection_count"] == 1

    assert result["detections"][0]["class_name"] == "helmet"
    assert result["detections"][0]["confidence"] == 0.95

    assert result["temporal_incident_created"] is False

    assert len(fake_inference) == 1


@pytest.mark.parametrize(
    "data,mime,expected_status",
    [
        (b"invalid image", "image/jpeg", 422),
        (b"", "image/jpeg", 422),
        (b"plain text", "text/plain", 415),
        (make_image("PNG"), "image/jpeg", 415),
        (
            make_image("PNG", size=(4097, 1)),
            "image/png",
            413,
        ),
    ],
)
def test_invalid_images(
    client,
    fake_inference,
    data,
    mime,
    expected_status,
):

    response = client.post(
        ENDPOINT,
        files={
            "file": ("test_image", data, mime)
        },
    )

    assert response.status_code == expected_status
    assert fake_inference == []


@pytest.mark.parametrize(
    "params",
    [
        {"inference_size": 320},
        {"confidence": 0.01},
        {"confidence": 1.5},
    ],
)
def test_invalid_parameters(
    client,
    fake_inference,
    params,
):

    response = client.post(
        ENDPOINT,
        params=params,
        files={
            "file": (
                "test.jpg",
                make_image(),
                "image/jpeg",
            )
        },
    )

    assert response.status_code == 422
    assert fake_inference == []


def test_oversized_image(
    client,
    fake_inference,
):

    response = client.post(
        ENDPOINT,
        files={
            "file": (
                "large.jpg",
                b"x" * (MAX_IMAGE_BYTES + 1),
                "image/jpeg",
            )
        },
    )

    assert response.status_code == 413
    assert fake_inference == []


def test_oversized_request(
    client,
    fake_inference,
):

    response = client.post(
        ENDPOINT,
        files={
            "file": (
                "large.jpg",
                b"x" * (MAX_IMAGE_BYTES + 65537),
                "image/jpeg",
            )
        },
    )

    assert response.status_code == 413
    assert fake_inference == []


def test_busy_engine(
    client,
    fake_inference,
):

    acquired = detection_api._inference_slot.acquire(
        blocking=False
    )

    assert acquired

    try:

        response = client.post(
            ENDPOINT,
            files={
                "file": (
                    "test.jpg",
                    make_image(),
                    "image/jpeg",
                )
            },
        )

        assert response.status_code == 503
        assert fake_inference == []

    finally:

        detection_api._inference_slot.release()


def test_inference_failure(
    client,
    monkeypatch,
):

    def broken_engine(*args, **kwargs):
        raise RuntimeError("Internal GPU failure")

    monkeypatch.setattr(
        detection_api,
        "run_image_detection",
        broken_engine,
    )

    response = client.post(
        ENDPOINT,
        files={
            "file": (
                "test.jpg",
                make_image(),
                "image/jpeg",
            )
        },
    )

    assert response.status_code == 503

    assert "Internal GPU failure" not in response.text

    assert response.json()["detail"] == (
        "Detection engine is unavailable"
    )

    # Failed inference must release the processing slot.
    assert detection_api._inference_slot.acquire(
        blocking=False
    )

    detection_api._inference_slot.release()
