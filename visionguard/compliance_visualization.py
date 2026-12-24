import cv2
import numpy as np

from visionguard.association import AssociationResult

from visionguard.compliance import (
    ComplianceResult,
    ComplianceStatus,
    EvidenceStatus,
)


STATUS_DISPLAY = {
    ComplianceStatus.UNKNOWN: (
        "Unknown", (180, 180, 180)
    ),
    ComplianceStatus.PENDING_COMPLIANCE: (
        "Pending compliance", (0, 200, 255)
    ),
    ComplianceStatus.COMPLIANT: (
        "Compliant", (80, 220, 100)
    ),
    ComplianceStatus.PENDING_VIOLATION: (
        "Pending violation", (0, 165, 255)
    ),
    ComplianceStatus.VIOLATION_ACTIVE: (
        "VIOLATION ACTIVE", (70, 70, 255)
    ),
    ComplianceStatus.PENDING_RECOVERY: (
        "Recovery pending", (0, 200, 255)
    ),
}


EVIDENCE_DISPLAY = {
    EvidenceStatus.PRESENT: "Present",
    EvidenceStatus.MISSING: "Missing",
    EvidenceStatus.UNKNOWN: "Unknown",
    EvidenceStatus.CONFLICTING: "Conflicting",
}


def draw_compliance_panel(
    frame: np.ndarray,
    observations: AssociationResult,
    compliance: ComplianceResult,
) -> np.ndarray:

    height, width = frame.shape[:2]

    panel_width = max(
        360, min(620, int(width * 0.25))
    )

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

    white = (255, 255, 255)
    gray = (180, 180, 180)
    green = (80, 220, 100)
    red = (70, 70, 255)

    write("VisionGuard AI", 32, green, 0.85)
    write("Temporal PPE compliance", 59, white)

    write(
        "Prototype - human review required",
        81, gray, 0.5
    )

    write(
        f"Session time: {compliance.timestamp:.2f}s",
        105, gray, 0.55
    )

    write(
        f"Observed workers: {len(compliance.workers)}",
        130, white
    )

    active_count = len(compliance.active_incidents)

    write(
        f"Active incidents: {active_count}",
        155,
        red if active_count else white,
        0.75,
    )

    def draw_category(name, category, y):

        label, color = STATUS_DISPLAY[category.status]

        write(f"{name}: {label}", y, color, 0.65)

        evidence = EVIDENCE_DISPLAY[category.observation]

        write(
            f"Evidence: {evidence} | "
            f"{category.continuous_seconds:.1f}s",
            y + 21,
            gray,
            0.5,
        )

    displayed = 0
    y = 192

    for worker in sorted(
        compliance.workers,
        key=lambda item: item.track_id,
    ):

        if y + 102 > height - 55:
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
            y, white, 0.75
        )

        draw_category(
            "Helmet", worker.helmet, y + 26
        )

        draw_category(
            "Vest", worker.vest, y + 76
        )

        displayed += 1
        y += 128

    if not compliance.workers:

        write(
            "No workers currently observed",
            y, gray, 0.6
        )

    remaining = len(compliance.workers) - displayed

    if remaining > 0:

        write(
            f"+ {remaining} more workers",
            height - 42, gray, 0.55
        )

    write(
        f"Unassigned PPE: {len(observations.unassigned)}",
        height - 18, gray, 0.55
    )

    return np.hstack((frame, panel))
