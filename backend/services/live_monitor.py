"""Local, single-session monitoring controller.

The worker owns capture, tracker, compliance, statistics and persistence.
Only the latest annotated JPEG is retained in memory. No source paths or
raw exception messages are returned by the HTTP API.
"""
from copy import deepcopy
import logging
from math import isfinite
from pathlib import Path
from threading import Event, Lock, Thread
from time import monotonic, perf_counter
from uuid import uuid4

from backend.config import ROOT_DIR
from backend.schemas.live import LiveStart, LiveState
from backend.services.image_detection import get_detector
from backend.services.inference_gate import INFERENCE_SLOT

logger = logging.getLogger(__name__)

ACTIVE_STATES = {"starting", "running", "stopping"}
VIDEO_SUFFIXES = {".mp4", ".avi", ".mov", ".mkv"}


class LiveBusy(RuntimeError):
    pass


class LiveNotFound(LookupError):
    pass


class InvalidSource(ValueError):
    pass


class LiveMonitoringManager:
    def __init__(self, *, video_dir: Path | None = None, session_factory=None):
        self.video_dir = video_dir or ROOT_DIR / "assets" / "video_test"
        self.session_factory = session_factory
        self._lock = Lock()
        self._stop = Event()
        self._stop_reason = "user_stop"
        self._thread: Thread | None = None
        self._frame: bytes | None = None
        self._state = LiveState(status="idle").model_dump()

    def sources(self) -> dict:
        root = self.video_dir.resolve()
        videos = []
        if root.is_dir():
            for path in sorted(root.iterdir()):
                if path.suffix.lower() not in VIDEO_SUFFIXES:
                    continue
                try:
                    resolved = path.resolve(strict=True)
                    if resolved.parent == root and resolved.is_file() and len(path.name) <= 255:
                        videos.append(path.name)
                except OSError:
                    continue
        return {"supported_camera_indices": list(range(4)), "videos": videos}

    def _resolve_source(self, payload: LiveStart):
        if payload.source_type == "webcam":
            if payload.video_name is not None:
                raise InvalidSource("Do not specify a video for webcam monitoring")
            return payload.camera_index, f"webcam_{payload.camera_index}"

        name = payload.video_name
        if not name or "/" in name or "\\" in name or name not in self.sources()["videos"]:
            raise InvalidSource("Select a video from the local video source list")
        root = self.video_dir.resolve()
        try:
            path = (root / name).resolve(strict=True)
        except OSError:
            raise InvalidSource("Selected video is unavailable") from None
        if path.parent != root or not path.is_file():
            raise InvalidSource("Selected video is unavailable")
        return str(path), name

    def snapshot(self, session_id: str | None = None) -> dict:
        with self._lock:
            self._check_id_locked(session_id)
            return deepcopy(self._state)

    def _check_id_locked(self, session_id):
        if session_id is not None and self._state["session_id"] != session_id:
            raise LiveNotFound("Live session not found")

    def _update(self, **fields):
        with self._lock:
            if fields.get("status") == "running" and self._state["status"] == "stopping":
                fields.pop("status")
            self._state.update(fields)

    def start(self, payload: LiveStart) -> dict:
        source, label = self._resolve_source(payload)
        with self._lock:
            if self._state["status"] in ACTIVE_STATES or (
                self._thread is not None and self._thread.is_alive()
            ):
                raise LiveBusy("A monitoring session is already active")
            if not INFERENCE_SLOT.acquire(blocking=False):
                raise LiveBusy("Detection engine is busy. Try again shortly.")

            session_id = uuid4().hex
            stop = Event()
            self._stop = stop
            self._stop_reason = "user_stop"
            self._frame = None
            self._state = LiveState(
                session_id=session_id,
                status="starting",
                source_type=payload.source_type,
                source_label=label,
                inference_size=payload.inference_size,
                max_frames=payload.max_frames,
                max_duration_seconds=payload.max_duration_seconds,
                time_basis="monotonic" if payload.source_type == "webcam" else "media",
                message="Opening source and preparing the AI pipeline",
            ).model_dump()

            try:
                self._thread = Thread(
                    target=self._run,
                    args=(session_id, payload, source, label, stop),
                    name="visionguard-live",
                    daemon=True,
                )
                self._thread.start()
            except Exception:
                self._thread = None
                self._state.update(status="failed", end_reason="worker_start_failed", message="Could not start monitoring worker")
                INFERENCE_SLOT.release()
                raise

            return deepcopy(self._state)

    def stop(self, session_id: str) -> dict:
        with self._lock:
            self._check_id_locked(session_id)
            if self._state["status"] in ACTIVE_STATES:
                self._stop.set()
                self._state.update(status="stopping", message="Stopping and finalizing the session")
            return deepcopy(self._state)

    def shutdown(self, timeout: float = 30.0):
        with self._lock:
            thread = self._thread
            if thread is not None and thread.is_alive():
                self._stop_reason = "server_shutdown"
                self._stop.set()
                if self._state["status"] in ACTIVE_STATES:
                    self._state.update(status="stopping", message="Backend is shutting down")
        if thread is not None and thread.is_alive():
            thread.join(timeout)
            if thread.is_alive():
                logger.error("Monitoring worker did not stop within the shutdown timeout")

    def frame_snapshot(self, session_id: str):
        with self._lock:
            self._check_id_locked(session_id)
            return self._state["frame_sequence"], self._frame, self._state["status"]

    def _publish(self, image: bytes, **fields):
        with self._lock:
            self._frame = image
            self._state.update(fields)
            self._state["frame_sequence"] += 1

    def _requested_outcome(self):
        with self._lock:
            reason = self._stop_reason
        return ("interrupted" if reason == "server_shutdown" else "completed", reason)

    @staticmethod
    def _recent_incidents(engine):
        return [incident.to_dict() for incident in engine.incidents[-10:]]

    def _run(self, session_id, payload, source, label, stop):
        cap = None
        engine = None
        stats = None
        persistence = None
        started_at = None
        processing_elapsed = 0.0
        first_timestamp = None
        last_timestamp = None
        width = None
        height = None
        source_fps = None
        phase = "initialization"
        status, reason = "failed", "initialization_error"
        message = "Monitoring could not be initialized"
        persistence_state = "not_started"

        try:
            # Lazy imports avoid loading the GPU model at API startup.
            import cv2
            from visionguard.tracking import PersonTrackingService
            from visionguard.association import PPEAssociationService
            from visionguard.compliance import TemporalComplianceEngine
            from visionguard.incidents import TimeBasis
            from visionguard.compliance_reporting import MonitoringStatistics
            from visionguard.tracking_visualization import draw_tracked_detections
            from visionguard.compliance_visualization import draw_compliance_panel
            from backend.services.persistence import MonitoringPersistence

            if stop.is_set():
                status, reason = self._requested_outcome()
                if status == "completed":
                    status = "interrupted"
                message = "Monitoring cancelled before capture"
                return

            phase = "opening_source"
            cap = cv2.VideoCapture(source)
            if not cap.isOpened():
                raise RuntimeError("Capture source could not be opened")

            is_webcam = payload.source_type == "webcam"
            if is_webcam:
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            else:
                source_fps = float(cap.get(cv2.CAP_PROP_FPS))
                if not isfinite(source_fps) or source_fps <= 0:
                    raise RuntimeError("Invalid media frame rate")

            phase = "loading_model"
            detector = get_detector()
            tracker = PersonTrackingService()
            associator = PPEAssociationService()
            engine = TemporalComplianceEngine(
                session_id=session_id,
                time_basis=TimeBasis.MONOTONIC if is_webcam else TimeBasis.MEDIA,
            )
            stats = MonitoringStatistics()

            if stop.is_set():
                status, reason = self._requested_outcome()
                if status == "completed":
                    status = "interrupted"
                message = "Monitoring cancelled before session creation"
                return

            phase = "starting_persistence"
            persistence = MonitoringPersistence(
                engine,
                source_type=payload.source_type,
                source_label=label,
                model_file=detector.model_path.name,
                inference_size=payload.inference_size,
                session_factory=self.session_factory,
            )
            persistence.start()
            persistence_state = "running"
            started_at = perf_counter()
            origin = monotonic()
            self._update(status="running", persistence_state="running", message="Monitoring source")
            phase = "processing"

            while True:
                if stop.is_set():
                    status, reason = self._requested_outcome()
                    message = "Monitoring stopped"
                    break
                if stats.frame_count >= payload.max_frames:
                    status, reason, message = "completed", "frame_limit", "Frame limit reached"
                    break
                if perf_counter() - started_at >= payload.max_duration_seconds:
                    status, reason, message = "completed", "duration_limit", "Duration limit reached"
                    break

                success, frame = cap.read()
                if not success:
                    if stop.is_set():
                        status, reason = self._requested_outcome()
                        message = "Monitoring stopped"
                    elif not is_webcam and stats.frame_count > 0:
                        status, reason, message = "completed", "capture_read_ended", "Video capture ended"
                    else:
                        status, reason, message = "failed", "capture_read_failed", "Source did not deliver a frame"
                    break
                if stop.is_set():
                    status, reason = self._requested_outcome()
                    message = "Monitoring stopped"
                    break

                timestamp = monotonic() - origin if is_webcam else float(cap.get(cv2.CAP_PROP_POS_MSEC)) / 1000.0
                if not isfinite(timestamp) or timestamp < 0 or (
                    not is_webcam and last_timestamp is not None and timestamp <= last_timestamp
                ):
                    raise RuntimeError("Video media timestamps did not advance reliably")

                height, width = frame.shape[:2]
                result = detector.detect(frame, imgsz=payload.inference_size, conf=0.10)
                tracks = tracker.update(result)
                observations = associator.associate(result, tracks)
                compliance_start = perf_counter()
                compliance = engine.update(observations, timestamp=timestamp)
                compliance_seconds = perf_counter() - compliance_start

                if first_timestamp is None:
                    first_timestamp = timestamp
                last_timestamp = timestamp

                stats.observe(observations, compliance, compliance_seconds)
                persistence.observe(compliance)

                annotated = draw_tracked_detections(frame, result, tracks, display_conf=0.25)
                monitored = draw_compliance_panel(annotated, observations, compliance)
                if monitored.shape[1] > 1600:
                    scale = 1600 / monitored.shape[1]
                    monitored = cv2.resize(
                        monitored,
                        (1600, max(1, round(monitored.shape[0] * scale))),
                        interpolation=cv2.INTER_AREA,
                    )
                encoded, jpeg = cv2.imencode(".jpg", monitored, [cv2.IMWRITE_JPEG_QUALITY, 75])
                if not encoded:
                    raise RuntimeError("Could not encode annotated frame")

                elapsed = perf_counter() - started_at
                workers = [
                    {
                        "track_id": worker.track_id,
                        "track_generation": worker.track_generation,
                        "helmet_evidence": worker.helmet.observation.value,
                        "helmet_status": worker.helmet.status.value,
                        "vest_evidence": worker.vest.observation.value,
                        "vest_status": worker.vest.status.value,
                    }
                    for worker in compliance.workers
                ]

                self._publish(
                    jpeg.tobytes(),
                    frames_processed=stats.frame_count,
                    elapsed_seconds=round(elapsed, 3),
                    pipeline_fps=round(stats.frame_count / elapsed, 3) if elapsed > 0 else None,
                    current_workers=len(workers),
                    worker_frame_observations=stats.worker_observations,
                    active_incidents=len(compliance.active_incidents),
                    incidents_total=len(engine.incidents),
                    workers=workers,
                    recent_incidents=self._recent_incidents(engine),
                )

        except Exception:
            logger.exception("Live monitoring failed in phase %s", phase)
            status = "failed"
            reason, message = {
                "opening_source": ("source_open_failed", "Could not open the camera or selected video"),
                "loading_model": ("model_load_failed", "Could not initialize the GPU detection pipeline"),
                "starting_persistence": ("persistence_start_failed", "Could not create a persistent monitoring session"),
                "processing": ("processing_error", "Monitoring encountered a processing error"),
            }.get(phase, ("initialization_error", "Could not initialize monitoring"))

        finally:
            try:
                processing_elapsed = perf_counter() - started_at if started_at is not None else 0.0
                if cap is not None:
                    try:
                        cap.release()
                    except Exception:
                        logger.exception("Capture release failed")
                        status, reason, message = "failed", "capture_cleanup_error", "Capture cleanup failed"

                if engine is not None:
                    active_before_end = len(engine.active_incidents)
                    engine.end_session()

                    if persistence is not None and persistence.started and stats is not None:
                        summary = {
                            "source": label,
                            "model": persistence.model_file,
                            "inference_size": payload.inference_size,
                            "frame_width": width,
                            "frame_height": height,
                            "source_fps": source_fps,
                            "timestamp_source": "time.monotonic" if payload.source_type == "webcam" else "CAP_PROP_POS_MSEC",
                            "first_observation_timestamp": first_timestamp,
                            "last_observation_timestamp": last_timestamp,
                            "observed_time_span_seconds": round(last_timestamp - first_timestamp, 3) if first_timestamp is not None and last_timestamp is not None else None,
                            "processing_seconds": round(processing_elapsed, 3),
                            "pipeline_fps": round(stats.frame_count / processing_elapsed, 3) if processing_elapsed > 0 and stats.frame_count > 0 else None,
                            "session_end_reason": reason,
                            **stats.build_summary(engine, active_before_end),
                        }
                        persistence.finish(summary, end_reason=reason, status=status)
                        persistence_state = "persisted"
            except Exception:
                logger.exception("Monitoring finalization failed")
                status, reason, message = "failed", "finalization_error", "Session finalization or database persistence could not be confirmed"
                if persistence is not None and persistence.started:
                    persistence_state = "failed_or_unconfirmed"
            finally:
                # Always release the shared reservation, even if cleanup fails.
                INFERENCE_SLOT.release()
                count = stats.frame_count if stats is not None else 0
                elapsed = processing_elapsed
                self._update(
                    status=status,
                    end_reason=reason,
                    message=message,
                    persistence_state=persistence_state,
                    frames_processed=count,
                    elapsed_seconds=round(elapsed, 3),
                    pipeline_fps=round(count / elapsed, 3) if count and elapsed > 0 else None,
                    current_workers=0,
                    worker_frame_observations=stats.worker_observations if stats is not None else 0,
                    active_incidents=len(engine.active_incidents) if engine is not None else 0,
                    incidents_total=len(engine.incidents) if engine is not None else 0,
                    workers=[],
                    recent_incidents=self._recent_incidents(engine) if engine is not None else [],
                )
