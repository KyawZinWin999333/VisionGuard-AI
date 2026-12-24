
from dataclasses import dataclass
from types import SimpleNamespace

import numpy as np
from ultralytics.engine.results import Boxes
from ultralytics.trackers.byte_tracker import BYTETracker

from visionguard.detection import DetectionResult


@dataclass(frozen=True, slots=True)
class TrackedPerson:
    track_id: int
    confidence: float
    bbox: tuple[float, float, float, float]
    detection_index: int


class PersonTrackingService:
    """Stateful ByteTrack service for person detections."""

    def __init__(self):

        self.config = SimpleNamespace(
            tracker_type="bytetrack",
            track_high_thresh=0.25,
            track_low_thresh=0.10,
            new_track_thresh=0.25,
            track_buffer=30,
            match_thresh=0.80,
            fuse_score=True,
        )

        self._tracker = BYTETracker(self.config)

    def update(
        self,
        result: DetectionResult,
    ) -> tuple[TrackedPerson, ...]:
        """Update person tracks using one frame of detections."""

        # Retain only class 0: Person
        people = [
            (index, detection)
            for index, detection in enumerate(result.detections)
            if detection.class_id == 0
        ]

        # Convert structured detections to Ultralytics Boxes
        rows = [
            [
                *detection.bbox,
                detection.confidence,
                detection.class_id,
            ]
            for _, detection in people
        ]

        data = np.asarray(
            rows,
            dtype=np.float32,
        ).reshape(-1, 6)

        boxes = Boxes(
            data,
            (result.height, result.width),
        )

        # Update even when no people are detected
        tracks = self._tracker.update(boxes)

        if tracks.size == 0:
            return ()

        if tracks.ndim != 2 or tracks.shape[1] != 8:
            raise RuntimeError(
                f"Unexpected tracking format: {tracks.shape}"
            )

        tracked_people = []

        for row in tracks:

            x1, y1, x2, y2 = row[:4]

            track_id = int(row[4])
            confidence = float(row[5])
            class_id = int(row[6])

            person_index = int(row[7])

            if class_id != 0:
                continue

            if not 0 <= person_index < len(people):
                raise RuntimeError(
                    "Invalid tracked detection index"
                )

            original_index = people[person_index][0]

            tracked_people.append(
                TrackedPerson(
                    track_id=track_id,
                    confidence=confidence,
                    bbox=(
                        float(x1),
                        float(y1),
                        float(x2),
                        float(y2),
                    ),
                    detection_index=original_index,
                )
            )

        return tuple(tracked_people)

    def reset(self):
        """Clear tracking state for a new video or stream."""

        self._tracker.reset()
