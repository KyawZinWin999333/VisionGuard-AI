
from dataclasses import replace

import numpy as np

from visionguard.detection import (
    Detection,
    DetectionResult,
)

from visionguard.tracking import TrackedPerson

from visionguard.visualization import draw_detections


def draw_tracked_detections(
    frame: np.ndarray,
    result: DetectionResult,
    tracks: tuple[TrackedPerson, ...],
    display_conf: float = 0.25,
) -> np.ndarray:

    render_detections = []

    tracked_indices = {
        track.detection_index
        for track in tracks
    }

    # Preserve PPE and untracked person detections
    for index, detection in enumerate(result.detections):

        if detection.confidence < display_conf:
            continue

        if index in tracked_indices:
            continue

        if detection.class_id == 0:

            render_detections.append(
                replace(
                    detection,
                    class_name="Person (untracked)",
                )
            )

        else:
            render_detections.append(detection)

    # Add tracked workers with persistent IDs
    for track in tracks:

        render_detections.append(
            Detection(
                class_id=0,
                class_name=f"Worker #{track.track_id}",
                confidence=track.confidence,
                bbox=track.bbox,
            )
        )

    # Create a temporary result for visualization only
    visual_result = replace(
        result,
        detections=tuple(render_detections),
    )

    return draw_detections(
        frame,
        visual_result,
    )
