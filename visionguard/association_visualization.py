
import cv2
import numpy as np

from visionguard.association import AssociationResult


STATE_DISPLAY = {
    "present_evidence": (
        "Detected",
        (80, 220, 100),
    ),
    "missing_evidence": (
        "Missing evidence",
        (0, 165, 255),
    ),
    "unknown": (
        "Unknown",
        (180, 180, 180),
    ),
    "conflicting_evidence": (
        "Conflicting",
        (220, 100, 220),
    ),
}


def draw_observation_panel(
    frame: np.ndarray,
    observations: AssociationResult,
) -> np.ndarray:

    height, width = frame.shape[:2]

    panel_width = max(
        360,
        min(620, int(width * 0.25)),
    )

    # Keep panel width even for video encoding
    panel_width += panel_width % 2

    panel = np.full(
        (height, panel_width, 3),
        (30, 25, 22),
        dtype=np.uint8,
    )

    font = cv2.FONT_HERSHEY_SIMPLEX

    def write(text, y, color, scale=0.65):

        while (
            cv2.getTextSize(
                text, font, scale, 1
            )[0][0] > panel_width - 32
            and scale > 0.2
        ):
            scale *= 0.9

        cv2.putText(
            panel,
            text,
            (16, y),
            font,
            scale,
            color,
            1,
            cv2.LINE_AA,
        )

    write(
        "VisionGuard AI",
        32,
        (80, 220, 100),
        0.85,
    )

    write(
        "PPE evidence - current frame",
        60,
        (255, 255, 255),
    )

    write(
        "Not a compliance decision",
        84,
        (160, 160, 160),
        0.5,
    )

    write(
        f"Active workers: {len(observations.workers)}",
        114,
        (255, 255, 255),
    )

    y = 150
    displayed = 0

    for worker in sorted(
        observations.workers,
        key=lambda item: item.track_id,
    ):

        if y + 100 > height - 40:
            break

        cv2.line(
            panel,
            (16, y - 20),
            (panel_width - 16, y - 20),
            (75, 75, 75),
            1,
        )

        write(
            f"Worker #{worker.track_id}",
            y,
            (255, 255, 255),
            0.75,
        )

        helmet_label, helmet_color = STATE_DISPLAY[
            worker.helmet.status
        ]

        vest_label, vest_color = STATE_DISPLAY[
            worker.vest.status
        ]

        write(
            f"Helmet: {helmet_label}",
            y + 30,
            helmet_color,
        )

        write(
            f"Vest: {vest_label}",
            y + 60,
            vest_color,
        )

        displayed += 1
        y += 110

    remaining = len(observations.workers) - displayed

    if remaining > 0 and y < height - 30:

        write(
            f"+ {remaining} more active workers",
            y,
            (180, 180, 180),
        )

    write(
        f"Unassigned PPE: {len(observations.unassigned)}",
        height - 18,
        (180, 180, 180),
        0.55,
    )

    return np.hstack((frame, panel))
