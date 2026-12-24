
from dataclasses import dataclass

from visionguard.detection import (
    Detection,
    DetectionResult,
)

from visionguard.tracking import TrackedPerson


@dataclass(frozen=True, slots=True)
class PPEEvidence:
    detection_index: int
    class_id: int
    confidence: float
    association_score: float


@dataclass(frozen=True, slots=True)
class PPEObservation:
    status: str
    positive: tuple[PPEEvidence, ...]
    negative: tuple[PPEEvidence, ...]


@dataclass(frozen=True, slots=True)
class WorkerPPEObservation:
    track_id: int
    helmet: PPEObservation
    vest: PPEObservation


@dataclass(frozen=True, slots=True)
class UnassignedPPE:
    detection_index: int
    reason: str


@dataclass(frozen=True, slots=True)
class AssociationResult:
    workers: tuple[WorkerPPEObservation, ...]
    unassigned: tuple[UnassignedPPE, ...]


def spatial_score(
    ppe: Detection,
    person: Detection,
) -> float | None:
    """Evaluate geometric compatibility between PPE and a person."""

    px1, py1, px2, py2 = person.bbox
    x1, y1, x2, y2 = ppe.bbox

    person_width = px2 - px1
    person_height = py2 - py1

    ppe_area = (x2 - x1) * (y2 - y1)

    if (
        person_width <= 0
        or person_height <= 0
        or x2 <= x1
        or y2 <= y1
    ):
        return None

    center_x = (x1 + x2) / 2
    center_y = (y1 + y2) / 2

    # PPE center should lie inside the person box
    if not (
        px1 <= center_x <= px2
        and py1 <= center_y <= py2
    ):
        return None

    # Calculate intersection area
    intersection_width = max(
        0.0,
        min(x2, px2) - max(x1, px1),
    )

    intersection_height = max(
        0.0,
        min(y2, py2) - max(y1, py1),
    )

    intersection = (
        intersection_width * intersection_height
    )

    containment = intersection / ppe_area

    # Require at least 60% of the PPE box inside the worker
    if containment < 0.60:
        return None

    # Relative vertical position within the person box
    relative_y = (
        center_y - py1
    ) / person_height

    # Helmet and no_helmet belong near the head
    if ppe.class_id in (1, 3):

        if not 0.0 <= relative_y <= 0.45:
            return None

    # Vest and no_vest belong near the torso
    elif ppe.class_id in (2, 4):

        if not 0.20 <= relative_y <= 0.85:
            return None

    else:
        return None

    person_center_x = (px1 + px2) / 2

    alignment = 1.0 - min(
        1.0,
        abs(center_x - person_center_x)
        / (person_width / 2),
    )

    # Geometric score, not a calibrated probability
    return 0.80 * containment + 0.20 * alignment


def build_observation(
    evidence: list[PPEEvidence],
    positive_class: int,
    negative_class: int,
) -> PPEObservation:

    positive = tuple(
        item for item in evidence
        if item.class_id == positive_class
    )

    negative = tuple(
        item for item in evidence
        if item.class_id == negative_class
    )

    if positive and negative:
        status = "conflicting_evidence"

    elif positive:
        status = "present_evidence"

    elif negative:
        status = "missing_evidence"

    else:
        status = "unknown"

    return PPEObservation(
        status=status,
        positive=positive,
        negative=negative,
    )


class PPEAssociationService:
    """Frame-level PPE evidence association."""

    def __init__(
        self,
        min_confidence: float = 0.25,
        ambiguity_margin: float = 0.10,
    ):

        self.min_confidence = min_confidence
        self.ambiguity_margin = ambiguity_margin

    def associate(
        self,
        result: DetectionResult,
        tracks: tuple[TrackedPerson, ...],
    ) -> AssociationResult:

        tracked_people = {}

        # Map original person detections to track IDs
        for track in tracks:

            index = track.detection_index

            if not 0 <= index < len(result.detections):
                raise ValueError("Invalid track detection index")

            if result.detections[index].class_id != 0:
                raise ValueError("Track must reference a person")

            if index in tracked_people:
                raise ValueError("Duplicate person track")

            tracked_people[index] = track.track_id

        # Include untracked people as possible competitors
        people = [
            (index, detection)
            for index, detection in enumerate(result.detections)
            if detection.class_id == 0
            and (
                detection.confidence >= self.min_confidence
                or index in tracked_people
            )
        ]

        evidence = {
            track.track_id: []
            for track in tracks
        }

        unassigned = []

        for index, ppe in enumerate(result.detections):

            if ppe.class_id not in (1, 2, 3, 4):
                continue

            if ppe.confidence < self.min_confidence:
                continue

            candidates = []

            for person_index, person in people:

                score = spatial_score(ppe, person)

                if score is not None:

                    candidates.append(
                        (person_index, score)
                    )

            if not candidates:

                unassigned.append(
                    UnassignedPPE(
                        index,
                        "no_matching_person",
                    )
                )

                continue

            candidates.sort(
                key=lambda candidate: candidate[1],
                reverse=True,
            )

            best_index, best_score = candidates[0]

            # Reject ambiguous assignments
            if len(candidates) > 1:

                second_score = candidates[1][1]

                if (
                    best_score - second_score
                    <= self.ambiguity_margin
                ):

                    unassigned.append(
                        UnassignedPPE(
                            index,
                            "ambiguous_association",
                        )
                    )

                    continue

            track_id = tracked_people.get(best_index)

            if track_id is None:

                unassigned.append(
                    UnassignedPPE(
                        index,
                        "matched_untracked_person",
                    )
                )

                continue

            # Avoid assigning PPE to weak person detections
            if (
                result.detections[best_index].confidence
                < self.min_confidence
            ):

                unassigned.append(
                    UnassignedPPE(
                        index,
                        "low_person_confidence",
                    )
                )

                continue

            evidence[track_id].append(
                PPEEvidence(
                    detection_index=index,
                    class_id=ppe.class_id,
                    confidence=ppe.confidence,
                    association_score=best_score,
                )
            )

        observations = []

        for track in tracks:

            worker_evidence = evidence[track.track_id]

            observations.append(
                WorkerPPEObservation(
                    track_id=track.track_id,
                    helmet=build_observation(
                        worker_evidence,
                        positive_class=1,
                        negative_class=3,
                    ),
                    vest=build_observation(
                        worker_evidence,
                        positive_class=2,
                        negative_class=4,
                    ),
                )
            )

        return AssociationResult(
            workers=tuple(observations),
            unassigned=tuple(unassigned),
        )
