"""Local monitoring controller tests using fake capture/inference and isolated SQLite."""
from pathlib import Path
from time import monotonic, sleep

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from backend.main import create_app
from backend.db.database import Base, build_engine, get_db
from backend.services.inference_gate import INFERENCE_SLOT
from backend.services.live_monitor import LiveMonitoringManager
from backend.services import live_monitor
from visionguard import association, tracking
from visionguard.detection import DetectionResult, InferenceTimings

PREFIX = "/api/v1/live"
TERMINAL = {"completed", "failed", "interrupted"}


class FakeCapture:
    def __init__(self, *, opened=True, delay=0.0, frame_limit=10000):
        self.opened = opened
        self.delay = delay
        self.frame_limit = frame_limit
        self.count = 0
        self.released = False

    def isOpened(self):
        return self.opened

    def set(self, *_):
        return True

    def get(self, prop):
        if prop == cv2.CAP_PROP_FPS:
            return 4.0
        if prop == cv2.CAP_PROP_POS_MSEC:
            return (self.count - 1) * 250.0
        return 0.0

    def read(self):
        sleep(self.delay)
        if self.count >= self.frame_limit:
            return False, None
        self.count += 1
        return True, np.zeros((240, 320, 3), dtype=np.uint8)

    def release(self):
        self.released = True


class FakeDetector:
    model_path = Path("test_model.pt")

    def detect(self, frame, **_):
        h, w = frame.shape[:2]
        return DetectionResult(w, h, (), InferenceTimings(0, 0, 0, 0))


class FakeTracker:
    def update(self, result):
        return ()


class MissingHelmetAssociation:
    def associate(self, result, tracks):
        worker = association.WorkerPPEObservation(
            track_id=1,
            helmet=association.PPEObservation("missing_evidence", (), ()),
            vest=association.PPEObservation("unknown", (), ()),
        )
        return association.AssociationResult((worker,), ())


@pytest.fixture
def app_client(tmp_path, monkeypatch):
    video_dir = tmp_path / "videos"
    video_dir.mkdir()
    (video_dir / "sample.mp4").write_bytes(b"synthetic placeholder; fake capture")
    engine = build_engine("sqlite:///" + (tmp_path / "live_test.db").as_posix())
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    application = create_app()
    monitor = LiveMonitoringManager(video_dir=video_dir, session_factory=factory)
    application.state.live_monitor = monitor

    def override_db():
        with factory() as db:
            yield db

    application.dependency_overrides[get_db] = override_db
    monkeypatch.setattr(live_monitor, "get_detector", lambda: FakeDetector())
    monkeypatch.setattr(tracking, "PersonTrackingService", FakeTracker)
    with TestClient(application) as client:
        yield client, monitor
    monitor.shutdown()
    engine.dispose()


def wait_state(client, predicate, timeout=10):
    deadline = monotonic() + timeout
    last = None
    while monotonic() < deadline:
        last = client.get(PREFIX + "/status").json()
        if predicate(last):
            return last
        sleep(0.02)
    pytest.fail(f"Timed out waiting for live session: {last}")


def test_sources_and_invalid_input(app_client):
    client, _ = app_client
    assert client.get(PREFIX + "/status").json()["status"] == "idle"
    assert client.get(PREFIX + "/sources").json()["videos"] == ["sample.mp4"]
    invalid = client.post(PREFIX + "/start", json={"source_type": "video", "video_name": "../sample.mp4"})
    assert invalid.status_code == 422
    assert client.post(PREFIX + "/start", json={"camera_index": -1}).status_code == 422
    assert client.post(PREFIX + "/start", json={"inference_size": 320}).status_code == 422
    assert client.get(PREFIX + "/bad/frame").status_code == 404


def test_video_persistence_and_incident_closure(app_client, monkeypatch):
    client, monitor = app_client
    cap = FakeCapture()
    monkeypatch.setattr(cv2, "VideoCapture", lambda _: cap)
    monkeypatch.setattr(association, "PPEAssociationService", MissingHelmetAssociation)

    response = client.post(PREFIX + "/start", json={
        "source_type": "video", "video_name": "sample.mp4",
        "inference_size": 640, "max_frames": 12,
    })
    assert response.status_code == 202
    session_id = response.json()["session_id"]
    state = wait_state(client, lambda item: item["status"] in TERMINAL)
    monitor.shutdown()

    assert state["status"] == "completed", state
    assert state["end_reason"] == "frame_limit"
    assert state["persistence_state"] == "persisted"
    assert state["frames_processed"] == 12
    assert state["time_basis"] == "media"
    assert state["incidents_total"] == 1
    assert state["active_incidents"] == 0
    assert cap.released

    record = client.get("/api/v1/sessions/" + session_id).json()
    assert record["session"]["status"] == "completed"
    assert record["statistics"]["frames_processed"] == 12
    assert record["incident_count"] == 1

    incidents = client.get("/api/v1/incidents", params={"session_id": session_id}).json()["items"]
    assert len(incidents) == 1
    assert incidents[0]["closure_reason"] == "session_ended"
    assert incidents[0]["recovered"] is False
    assert incidents[0]["review_status"] == "pending"

    # The actual annotated JPEG and terminal multipart stream are returned.
    image = client.get(PREFIX + "/" + session_id + "/frame")
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/jpeg"
    assert image.content.startswith(b"\xff\xd8")
    stream = client.get(PREFIX + "/" + session_id + "/stream")
    assert stream.status_code == 200
    assert b"--frame--" in stream.content


def test_webcam_stop_concurrency_and_restart(app_client, monkeypatch):
    client, monitor = app_client
    captures = []
    def open_capture(_):
        cap = FakeCapture(delay=0.02)
        captures.append(cap)
        return cap

    monkeypatch.setattr(cv2, "VideoCapture", open_capture)
    first = client.post(PREFIX + "/start", json={"source_type": "webcam", "max_frames": 5000})
    assert first.status_code == 202
    session_id = first.json()["session_id"]
    wait_state(client, lambda item: item["status"] == "running" and item["frames_processed"] >= 1)

    assert client.post(PREFIX + "/start", json={}).status_code == 409
    assert not INFERENCE_SLOT.acquire(blocking=False)
    busy = client.post("/api/v1/detection/image", files={"file": ("test.jpg", b"dummy", "image/jpeg")})
    assert busy.status_code == 503
    assert client.post(PREFIX + "/incorrect/stop").status_code == 404
    assert client.post(PREFIX + "/" + session_id + "/stop").status_code == 200

    final = wait_state(client, lambda item: item["status"] in TERMINAL)
    monitor.shutdown()
    assert final["status"] == "completed"
    assert final["end_reason"] == "user_stop"
    assert final["persistence_state"] == "persisted"
    assert captures[0].released
    assert INFERENCE_SLOT.acquire(blocking=False)
    INFERENCE_SLOT.release()

    again = client.post(PREFIX + "/start", json={"max_frames": 2})
    assert again.status_code == 202
    assert again.json()["session_id"] != session_id
    second = wait_state(client, lambda item: item["status"] in TERMINAL)
    assert second["frames_processed"] == 2
    assert second["persistence_state"] == "persisted"
    assert captures[1].released


def test_camera_open_failure_releases_slot(app_client, monkeypatch):
    client, monitor = app_client
    cap = FakeCapture(opened=False)
    monkeypatch.setattr(cv2, "VideoCapture", lambda _: cap)
    response = client.post(PREFIX + "/start", json={})
    assert response.status_code == 202
    session_id = response.json()["session_id"]
    state = wait_state(client, lambda item: item["status"] in TERMINAL)
    monitor.shutdown()
    assert state["status"] == "failed"
    assert state["end_reason"] == "source_open_failed"
    assert state["persistence_state"] == "not_started"
    assert cap.released
    assert client.get("/api/v1/sessions/" + session_id).status_code == 404
    assert INFERENCE_SLOT.acquire(blocking=False)
    INFERENCE_SLOT.release()
