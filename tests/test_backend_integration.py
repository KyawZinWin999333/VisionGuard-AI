
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from backend.main import create_app
from backend.db.database import Base, build_engine, get_db

from backend.db.models import (
    IncidentRecord,
    IncidentEvidence,
    MonitoringSession,
)

from backend.repositories.monitoring import MonitoringRepository
from backend.repositories.incidents import IncidentRepository
from backend.services.persistence import MonitoringPersistence

from visionguard.association import (
    AssociationResult,
    WorkerPPEObservation,
    PPEObservation,
)

from visionguard.compliance import TemporalComplianceEngine
from visionguard.compliance_reporting import MonitoringStatistics
from visionguard.incidents import TimeBasis


API = "/api/v1"


@pytest.fixture
def database(tmp_path):

    url = "sqlite:///" + (
        tmp_path / "visionguard_test.db"
    ).as_posix()

    engine = build_engine(url)
    Base.metadata.create_all(engine)

    factory = sessionmaker(
        bind=engine,
        expire_on_commit=False,
    )

    yield url, engine, factory

    engine.dispose()


def make_client(factory):

    app = create_app()

    def override_db():

        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_db

    return TestClient(app)


@pytest.fixture
def client(database):

    with make_client(database[2]) as test_client:
        yield test_client


def create_session(client, source_type):

    response = client.post(
        f"{API}/sessions",
        json={
            "source_type": source_type,
            "source_label": f"test_{source_type}",
            "inference_size": 960,
        },
    )

    assert response.status_code == 201

    return response.json()


def run_monitoring_case(
    factory,
    reason,
    review_client=None,
):

    category = (
        "vest"
        if reason == "track_lost"
        else "helmet"
    )

    source_type = (
        "webcam"
        if reason == "track_lost"
        else "video"
    )

    time_basis = (
        TimeBasis.MONOTONIC
        if source_type == "webcam"
        else TimeBasis.MEDIA
    )

    engine = TemporalComplianceEngine(
        session_id=f"test-{reason}",
        time_basis=time_basis,
    )

    persistence = MonitoringPersistence(
        engine,
        source_type=source_type,
        source_label="synthetic_test",
        model_file="ppe_v2a_960_best.pt",
        inference_size=960,
        session_factory=factory,
    )

    statistics = MonitoringStatistics()

    persistence.start()

    def observe(timestamp, state, visible=True):

        helmet = PPEObservation(
            state if category == "helmet" else "unknown",
            (),
            (),
        )

        vest = PPEObservation(
            state if category == "vest" else "unknown",
            (),
            (),
        )

        workers = (
            (WorkerPPEObservation(1, helmet, vest),)
            if visible
            else ()
        )

        association = AssociationResult(workers, ())

        result = engine.update(
            association,
            timestamp,
        )

        statistics.observe(
            association,
            result,
            0.0,
        )

        persistence.observe(result)

    for timestamp in (0.0, 0.5, 1.0, 1.5, 2.0):
        observe(timestamp, "missing_evidence")

    assert len(engine.active_incidents) == 1

    initial = engine.active_incidents[0]

    with factory.begin() as db:

        repository = IncidentRepository(db)

        repository.save(initial)
        repository.save(initial)

        count = db.scalar(
            select(func.count())
            .select_from(IncidentRecord)
            .where(
                IncidentRecord.session_id
                == engine.session_id
            )
        )

        assert count == 1

    if review_client is not None:

        response = review_client.patch(
            f"{API}/incidents/{initial.incident_id}/review",
            json={
                "review_status": "confirmed",
                "review_notes": "Synthetic integration test",
            },
        )

        assert response.status_code == 200
        assert response.json()["status"] == "active"

    if reason == "recovered":

        for timestamp in (2.5, 3.0, 3.5):
            observe(timestamp, "present_evidence")

    elif reason == "track_lost":

        observe(
            7.0,
            "unknown",
            visible=False,
        )

    active_before_end = len(engine.active_incidents)

    engine.end_session()

    summary = statistics.build_summary(
        engine,
        active_before_end,
    )

    # Synthetic timing values for analytics testing only.
    duration = {
        "recovered": 2.0,
        "track_lost": 3.0,
        "session_ended": 5.0,
    }[reason]

    summary["processing_seconds"] = duration

    summary["pipeline_fps"] = (
        summary["frames_processed"] / duration
    )

    persistence.finish(
        summary,
        end_reason="frame_limit",
    )

    # Repeated finalization must be harmless.
    persistence.finish(
        summary,
        end_reason="frame_limit",
    )

    # A stale update must not reopen a closed incident.
    with factory.begin() as db:

        record = IncidentRepository(db).save(initial)

        assert record.status == "closed"
        assert record.closure_reason == reason

    return initial.incident_id, engine.session_id


@pytest.fixture
def seeded(database):

    return {
        reason: run_monitoring_case(
            database[2],
            reason,
        )
        for reason in (
            "recovered",
            "track_lost",
            "session_ended",
        )
    }


def test_session_management(client, database):

    video = create_session(client, "video")
    webcam = create_session(client, "webcam")

    assert video["status"] == "created"
    assert video["time_basis"] == "media"
    assert webcam["time_basis"] == "monotonic"

    page = client.get(
        f"{API}/sessions",
        params={
            "source_type": "video",
            "limit": 1,
        },
    ).json()

    assert page["total"] == 1
    assert len(page["items"]) == 1

    video_id = video["session_id"]

    details = client.get(
        f"{API}/sessions/{video_id}"
    ).json()

    assert details["statistics"] is None
    assert details["incident_count"] == 0

    response = client.post(
        f"{API}/sessions/{video_id}/terminate"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "interrupted"

    assert response.json()["session_end_reason"] == (
        "cancelled_before_start"
    )

    repeated = client.post(
        f"{API}/sessions/{video_id}/terminate"
    )

    assert repeated.json() == response.json()

    with database[2].begin() as db:

        MonitoringRepository(db).start_session(
            webcam["session_id"]
        )

    response = client.post(
        f"{API}/sessions/{webcam['session_id']}/terminate"
    )

    assert response.status_code == 409


def test_session_validation(client):

    for label in ("../test.mp4", "", "folder/test.mp4"):

        response = client.post(
            f"{API}/sessions",
            json={
                "source_type": "video",
                "source_label": label,
            },
        )

        assert response.status_code == 422

    assert client.get(
        f"{API}/sessions/nonexistent"
    ).status_code == 404

    assert client.get(
        f"{API}/sessions",
        params={"limit": 101},
    ).status_code == 422


@pytest.mark.parametrize(
    "reason",
    [
        "recovered",
        "track_lost",
        "session_ended",
    ],
)
def test_incident_lifecycle(
    client,
    database,
    reason,
):

    incident_id, session_id = run_monitoring_case(
        database[2],
        reason,
        review_client=client,
    )

    result = client.get(
        f"{API}/incidents/{incident_id}"
    ).json()["incident"]

    assert result["status"] == "closed"
    assert result["closure_reason"] == reason

    assert result["recovered"] == (
        reason == "recovered"
    )

    assert result["review_status"] == "confirmed"
    assert result["review_notes"] == (
        "Synthetic integration test"
    )

    details = client.get(
        f"{API}/sessions/{session_id}"
    ).json()

    assert details["session"]["status"] == "completed"
    assert details["incident_count"] == 1

    assert details["statistics"]["frames_processed"] > 0

    assert "incidents" not in (
        details["statistics"]["summary"]
    )


def test_incident_filtering_and_review(
    client,
    database,
    seeded,
):

    first = client.get(
        f"{API}/incidents",
        params={"limit": 1, "offset": 0},
    ).json()

    second = client.get(
        f"{API}/incidents",
        params={"limit": 1, "offset": 1},
    ).json()

    assert first["total"] == 3
    assert second["total"] == 3

    assert first["items"][0]["incident_id"] != (
        second["items"][0]["incident_id"]
    )

    helmets = client.get(
        f"{API}/incidents",
        params={"category": "helmet"},
    ).json()

    assert helmets["total"] == 2

    lost = client.get(
        f"{API}/incidents",
        params={"closure_reason": "track_lost"},
    ).json()

    assert lost["total"] == 1

    incident_id = seeded["recovered"][0]

    review = client.patch(
        f"{API}/incidents/{incident_id}/review",
        json={
            "review_status": "dismissed",
            "review_notes": "Test review",
        },
    )

    assert review.status_code == 200
    assert review.json()["status"] == "closed"
    assert review.json()["recovered"] is True
    assert review.json()["review_status"] == "dismissed"

    dismissed = client.get(
        f"{API}/incidents",
        params={"review_status": "dismissed"},
    ).json()

    assert dismissed["total"] == 1

    with database[2].begin() as db:

        db.add(
            IncidentEvidence(
                incident_id=incident_id,
                evidence_type="image",
                storage_key="synthetic/test.jpg",
                content_type="image/jpeg",
            )
        )

    detail = client.get(
        f"{API}/incidents/{incident_id}"
    ).json()

    assert len(detail["evidence"]) == 1
    assert "storage_key" not in detail["evidence"][0]

    assert client.get(
        f"{API}/incidents/nonexistent"
    ).status_code == 404


def test_analytics(client, seeded):

    response = client.get(
        f"{API}/analytics/summary"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["sessions_total"] == 3
    assert result["incidents_total"] == 3
    assert result["recovered_incidents"] == 1

    assert result["frames_processed"] == 19
    assert result["worker_frame_observations"] == 18

    assert result["aggregate_pipeline_fps"] == 1.9

    assert result["incidents_by_category"] == {
        "helmet": 2,
        "vest": 1,
    }

    categories = client.get(
        f"{API}/analytics/categories"
    ).json()["items"]

    assert sum(
        item["total"]
        for item in categories
    ) == 3

    trends = client.get(
        f"{API}/analytics/trends",
        params={"days": 7},
    ).json()

    assert len(trends["items"]) == 7

    assert sum(
        point["total"]
        for point in trends["items"]
    ) == 3


def test_database_restart(database):

    url, engine, factory = database

    incident_id, session_id = run_monitoring_case(
        factory,
        "recovered",
    )

    engine.dispose()

    reopened = build_engine(url)

    try:

        reopened_factory = sessionmaker(
            bind=reopened,
            expire_on_commit=False,
        )

        with make_client(reopened_factory) as client:

            session_response = client.get(
                f"{API}/sessions/{session_id}"
            )

            incident_response = client.get(
                f"{API}/incidents/{incident_id}"
            )

            assert session_response.status_code == 200
            assert incident_response.status_code == 200

            assert session_response.json()[
                "session"
            ]["status"] == "completed"

            assert incident_response.json()[
                "incident"
            ]["recovered"] is True

    finally:

        reopened.dispose()


def test_database_foreign_keys(database):

    with pytest.raises(IntegrityError):

        with database[2].begin() as db:

            db.add(
                IncidentRecord(
                    incident_id="orphan",
                    session_id="nonexistent-session",
                    track_id=1,
                    track_generation=1,
                    category="helmet",
                    time_basis="media",
                    first_missing_at=0.0,
                    confirmed_at=2.0,
                )
            )
