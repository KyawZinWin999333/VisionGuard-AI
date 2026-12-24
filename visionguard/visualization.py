
import cv2
import numpy as np

from visionguard.detection import DetectionResult


# OpenCV uses BGR color order
CLASS_COLORS = {
    0: (255, 120, 40),   # Person: blue
    1: (45, 190, 50),    # Helmet: green
    2: (45, 190, 50),    # Vest: green
    3: (0, 165, 255),    # No helmet: orange
    4: (0, 165, 255),    # No vest: orange
}


def draw_detections(
    frame: np.ndarray,
    result: DetectionResult,
) -> np.ndarray:
    """Draw detections without modifying the original frame."""

    if frame.shape[:2] != (result.height, result.width):
        raise ValueError("Frame dimensions do not match detections")

    annotated = frame.copy()

    height, width = annotated.shape[:2]

    font = cv2.FONT_HERSHEY_SIMPLEX

    font_scale = max(
        0.45,
        min(1.0, width / 1500)
    )

    thickness = max(2, round(width / 600))

    # Draw larger boxes first
    ordered = sorted(
        result.detections,
        key=lambda d: (
            (d.bbox[2] - d.bbox[0])
            * (d.bbox[3] - d.bbox[1])
        ),
        reverse=True,
    )

    for detection in ordered:

        x1, y1, x2, y2 = (
            round(value) for value in detection.bbox
        )

        # Keep coordinates inside the image
        x1 = max(0, min(x1, width - 1))
        x2 = max(0, min(x2, width - 1))
        y1 = max(0, min(y1, height - 1))
        y2 = max(0, min(y2, height - 1))

        if x2 <= x1 or y2 <= y1:
            continue

        color = CLASS_COLORS.get(
            detection.class_id,
            (200, 200, 200)
        )

        # Draw the bounding box
        cv2.rectangle(
            annotated,
            (x1, y1),
            (x2, y2),
            color,
            thickness,
        )

        # Create the label
        label = (
            f"{detection.class_name} "
            f"{detection.confidence:.1%}"
        )

        (text_width, text_height), baseline = cv2.getTextSize(
            label,
            font,
            font_scale,
            1,
        )

        padding = 5

        label_width = text_width + padding * 2
        label_height = text_height + baseline + padding * 2

        # Prevent the label from leaving image boundaries
        label_x = min(
            x1,
            max(0, width - label_width)
        )

        if y1 >= label_height:
            label_y = y1 - label_height
        else:
            label_y = min(
                y1,
                max(0, height - label_height)
            )

        # Draw the label background
        cv2.rectangle(
            annotated,
            (label_x, label_y),
            (
                min(width - 1, label_x + label_width),
                min(height - 1, label_y + label_height),
            ),
            color,
            -1,
        )

        # Draw the label text
        cv2.putText(
            annotated,
            label,
            (
                label_x + padding,
                label_y + text_height + padding,
            ),
            font,
            font_scale,
            (0, 0, 0),
            1,
            cv2.LINE_AA,
        )

    return annotated
