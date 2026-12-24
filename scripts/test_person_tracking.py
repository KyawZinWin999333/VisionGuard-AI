
from visionguard.detection import (
    Detection,
    DetectionResult,
    InferenceTimings,
)

from visionguard.tracking import PersonTrackingService


def make_result(detections):

    return DetectionResult(
        width=640,
        height=480,
        detections=tuple(detections),
        timings=InferenceTimings(
            preprocess_ms=None,
            inference_ms=None,
            postprocess_ms=None,
            service_ms=0.0,
        ),
    )


def main():

    print("\n=== PERSON TRACKING TEST ===")

    tracker = PersonTrackingService()

    initial_ids = None

    for frame_index in range(6):

        movement = frame_index * 5

        person_a = Detection(
            class_id=0,
            class_name="Person",
            confidence=0.92,
            bbox=(
                100.0 + movement,
                100.0,
                180.0 + movement,
                350.0,
            ),
        )

        person_b = Detection(
            class_id=0,
            class_name="Person",
            confidence=0.88,
            bbox=(
                400.0 - movement,
                100.0,
                480.0 - movement,
                350.0,
            ),
        )

        helmet = Detection(
            class_id=1,
            class_name="helmet",
            confidence=0.95,
            bbox=(
                120.0 + movement,
                100.0,
                160.0 + movement,
                140.0,
            ),
        )

        result = make_result(
            [person_a, person_b, helmet]
        )

        tracks = tracker.update(result)

        ids = sorted(
            track.track_id for track in tracks
        )

        print(f"Frame {frame_index + 1}: IDs {ids}")

        assert len(tracks) == 2, (
            "Expected exactly two tracked people"
        )

        # Check ID persistence for each person
        ordered_tracks = sorted(
            tracks,
            key=lambda track: track.bbox[0],
        )

        ordered_ids = tuple(
            track.track_id for track in ordered_tracks
        )

        if initial_ids is None:
            initial_ids = ordered_ids

        else:
            assert ordered_ids == initial_ids, (
                "Tracking IDs changed unexpectedly"
            )

        # Helmet must not enter person tracking
        assert all(
            result.detections[t.detection_index].class_id == 0
            for t in tracks
        )

    print("\nTesting empty frame...")

    empty_tracks = tracker.update(
        make_result([])
    )

    assert len(empty_tracks) == 0

    print("Empty frame handling: PASSED")

    tracker.reset()

    print("Tracker reset: PASSED")

    print("\nID persistence: PASSED")
    print("Person-only filtering: PASSED")
    print("=== TRACKING TEST COMPLETED ===")


if __name__ == "__main__":
    main()
