
from visionguard.detection import (
    Detection,
    DetectionResult,
    InferenceTimings,
)

from visionguard.tracking import TrackedPerson

from visionguard.association import PPEAssociationService


def make_result(detections):

    return DetectionResult(
        width=640,
        height=480,
        detections=tuple(detections),
        timings=InferenceTimings(
            None, None, None, 0.0
        ),
    )


def main():

    print("\n=== PPE ASSOCIATION TEST ===")

    association = PPEAssociationService()

    person_a = Detection(
        0, "Person", 0.95,
        (100, 100, 250, 450),
    )

    person_b = Detection(
        0, "Person", 0.92,
        (350, 100, 500, 450),
    )

    helmet_a = Detection(
        1, "helmet", 0.95,
        (130, 110, 210, 170),
    )

    vest_a = Detection(
        2, "vest", 0.89,
        (120, 220, 230, 330),
    )

    missing_helmet_b = Detection(
        3, "no_helmet", 0.83,
        (380, 115, 460, 175),
    )

    false_vest = Detection(
        2, "vest", 0.32,
        (10, 200, 70, 330),
    )

    tracks = (
        TrackedPerson(
            1, 0.95, person_a.bbox, 0
        ),
        TrackedPerson(
            2, 0.92, person_b.bbox, 1
        ),
    )

    result = make_result([
        person_a,
        person_b,
        helmet_a,
        vest_a,
        missing_helmet_b,
        false_vest,
    ])

    observations = association.associate(
        result,
        tracks,
    )

    workers = {
        worker.track_id: worker
        for worker in observations.workers
    }

    for worker in observations.workers:

        print(f"\nWorker #{worker.track_id}")

        print(f"Helmet: {worker.helmet.status}")
        print(f"Vest: {worker.vest.status}")

    assert workers[1].helmet.status == "present_evidence"
    assert workers[1].vest.status == "present_evidence"

    assert workers[2].helmet.status == "missing_evidence"
    assert workers[2].vest.status == "unknown"

    assert any(
        item.detection_index == 5
        and item.reason == "no_matching_person"
        for item in observations.unassigned
    )

    print("\nCorrect worker assignment: PASSED")
    print("Explicit missing PPE evidence: PASSED")
    print("Unknown state preservation: PASSED")
    print("Unmatched PPE rejection: PASSED")

    # Test conflicting evidence
    conflict = Detection(
        3, "no_helmet", 0.85,
        (130, 110, 210, 170),
    )

    conflict_result = make_result([
        person_a,
        helmet_a,
        conflict,
    ])

    conflict_observations = association.associate(
        conflict_result,
        (tracks[0],),
    )

    assert (
        conflict_observations.workers[0].helmet.status
        == "conflicting_evidence"
    )

    print("Conflicting evidence: PASSED")

    # Test overlapping workers
    overlapping_person = Detection(
        0, "Person", 0.92,
        (110, 100, 260, 450),
    )

    overlap_result = make_result([
        person_a,
        overlapping_person,
        helmet_a,
    ])

    overlap_tracks = (
        tracks[0],
        TrackedPerson(
            2, 0.92,
            overlapping_person.bbox,
            1,
        ),
    )

    overlap_observations = association.associate(
        overlap_result,
        overlap_tracks,
    )

    assert any(
        item.reason == "ambiguous_association"
        for item in overlap_observations.unassigned
    )

    assert all(
        worker.helmet.status == "unknown"
        for worker in overlap_observations.workers
    )

    print("Ambiguous assignment rejection: PASSED")

    print("\n=== PPE ASSOCIATION TEST PASSED ===")


if __name__ == "__main__":
    main()
