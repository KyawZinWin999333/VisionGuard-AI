from datetime import (
    datetime,
    time,
    timedelta,
    timezone,
)
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from backend.db.database import get_db

from backend.db.models import (
    MonitoringSession,
    IncidentRecord,
    SessionStatistics,
)

from backend.schemas.analytics import (
    AnalyticsSummary,
    TrendResponse,
    CategoryDistribution,
)


router = APIRouter(
    prefix="/analytics",
    tags=["Analytics"],
)

DbSession = Annotated[Session, Depends(get_db)]


def grouped_counts(db, column, keys):

    counts = {
        key: 0
        for key in keys
    }

    rows = db.execute(
        select(column, func.count())
        .group_by(column)
    ).all()

    for key, count in rows:
        counts[key] = count

    return counts


@router.get(
    "/summary",
    response_model=AnalyticsSummary,
)
def dashboard_summary(db: DbSession):

    session_counts = grouped_counts(
        db,
        MonitoringSession.status,
        [
            "created",
            "running",
            "completed",
            "failed",
            "interrupted",
        ],
    )

    incident_counts = grouped_counts(
        db,
        IncidentRecord.status,
        ["active", "closed"],
    )

    review_counts = grouped_counts(
        db,
        IncidentRecord.review_status,
        ["pending", "confirmed", "dismissed"],
    )

    categories = grouped_counts(
        db,
        IncidentRecord.category,
        ["helmet", "vest"],
    )

    recovered = db.scalar(
        select(func.count())
        .select_from(IncidentRecord)
        .where(
            IncidentRecord.status == "closed",
            IncidentRecord.closure_reason == "recovered",
        )
    )

    statistics = db.scalars(
        select(SessionStatistics)
    ).all()

    observation_types = [
        "present_evidence",
        "missing_evidence",
        "unknown",
        "conflicting_evidence",
    ]

    observations = {
        category: {
            state: 0
            for state in observation_types
        }
        for category in ("helmet", "vest")
    }

    for record in statistics:

        for category in ("helmet", "vest"):

            counts = record.summary.get(
                f"{category}_observations",
                {},
            )

            for state in observation_types:

                observations[category][state] += (
                    counts.get(state, 0)
                )

    timed_records = [

        record
        for record in statistics

        if record.processing_seconds is not None
        and record.processing_seconds > 0
    ]

    total_timed_frames = sum(
        record.frames_processed
        for record in timed_records
    )

    total_processing_time = sum(
        record.processing_seconds
        for record in timed_records
    )

    aggregate_fps = (
        round(
            total_timed_frames / total_processing_time,
            3,
        )
        if total_processing_time > 0
        else None
    )

    return {
        "sessions_total": sum(session_counts.values()),
        "sessions_by_status": session_counts,
        "incidents_total": sum(incident_counts.values()),
        "incidents_by_status": incident_counts,
        "incidents_by_review": review_counts,
        "incidents_by_category": categories,
        "recovered_incidents": recovered or 0,
        "frames_processed": sum(
            record.frames_processed
            for record in statistics
        ),
        "worker_frame_observations": sum(
            record.worker_frame_observations
            for record in statistics
        ),
        "unique_track_generations_total": sum(
            record.unique_track_generations
            for record in statistics
        ),
        "aggregate_pipeline_fps": aggregate_fps,
        "timed_sessions": len(timed_records),
        "observation_counts": observations,
    }


@router.get(
    "/trends",
    response_model=TrendResponse,
)
def incident_trends(
    db: DbSession,
    days: Annotated[int, Query(ge=1, le=90)] = 7,
):

    today = datetime.now(timezone.utc).date()

    first_day = today - timedelta(days=days - 1)

    start = datetime.combine(
        first_day,
        time.min,
        tzinfo=timezone.utc,
    )

    end = datetime.combine(
        today + timedelta(days=1),
        time.min,
        tzinfo=timezone.utc,
    )

    points = {}

    for index in range(days):

        day = first_day + timedelta(days=index)

        points[day] = {
            "date_utc": day,
            "helmet": 0,
            "vest": 0,
            "total": 0,
        }

    rows = db.execute(
        select(
            IncidentRecord.recorded_at_utc,
            IncidentRecord.category,
        )
        .where(
            IncidentRecord.recorded_at_utc >= start,
            IncidentRecord.recorded_at_utc < end,
        )
    ).all()

    for recorded_at, category in rows:

        day = recorded_at.date()

        if day in points:
            points[day][category] += 1
            points[day]["total"] += 1

    return {
        "days": days,
        "time_basis": "recorded_at_utc",
        "items": list(points.values()),
    }


@router.get(
    "/categories",
    response_model=CategoryDistribution,
)
def category_distribution(db: DbSession):

    items = {
        category: {
            "category": category,
            "active": 0,
            "closed": 0,
            "total": 0,
        }
        for category in ("helmet", "vest")
    }

    rows = db.execute(
        select(
            IncidentRecord.category,
            IncidentRecord.status,
            func.count(),
        )
        .group_by(
            IncidentRecord.category,
            IncidentRecord.status,
        )
    ).all()

    for category, status, count in rows:

        items[category][status] = count
        items[category]["total"] += count

    return {
        "items": list(items.values()),
    }