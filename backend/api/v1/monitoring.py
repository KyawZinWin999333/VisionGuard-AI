from dataclasses import asdict
from typing import Annotated
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
)

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from backend.db.database import get_db

from backend.db.models import (
    MonitoringSession,
    IncidentRecord,
    SessionStatistics,
)

from backend.repositories.monitoring import MonitoringRepository

from backend.schemas.monitoring import (
    SessionCreate,
    SessionRead,
    SessionDetail,
    SessionPage,
    SessionStatus,
    SourceType,
)

from visionguard.compliance_config import ComplianceConfig


router = APIRouter(
    prefix="/sessions",
    tags=["Monitoring Sessions"],
)

DbSession = Annotated[Session, Depends(get_db)]


def get_session_or_404(
    db: Session,
    session_id: str,
):

    record = db.get(MonitoringSession, session_id)

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Monitoring session not found",
        )

    return record


@router.get("", response_model=SessionPage)
def list_sessions(
    db: DbSession,
    status: SessionStatus | None = None,
    source_type: SourceType | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):

    filters = []

    if status is not None:
        filters.append(
            MonitoringSession.status == status
        )

    if source_type is not None:
        filters.append(
            MonitoringSession.source_type == source_type
        )

    total = db.scalar(
        select(func.count())
        .select_from(MonitoringSession)
        .where(*filters)
    )

    records = db.scalars(
        select(MonitoringSession)
        .where(*filters)
        .order_by(
            MonitoringSession.created_at_utc.desc(),
            MonitoringSession.session_id.desc(),
        )
        .limit(limit)
        .offset(offset)
    ).all()

    return {
        "total": total or 0,
        "limit": limit,
        "offset": offset,
        "items": records,
    }


@router.post(
    "",
    response_model=SessionRead,
    status_code=201,
)
def create_session(
    payload: SessionCreate,
    request: Request,
    db: DbSession,
):

    from visionguard.detection import DEFAULT_MODEL

    settings = request.app.state.settings

    time_basis = (
        "media"
        if payload.source_type == "video"
        else "monotonic"
    )

    with db.begin():

        repository = MonitoringRepository(db)

        record = repository.create_session(
            session_id=uuid4().hex,
            source_type=payload.source_type,
            source_label=payload.source_label,
            model_file=DEFAULT_MODEL.name,
            inference_size=(
                payload.inference_size
                or settings.inference_size
            ),
            time_basis=time_basis,
            config_snapshot=asdict(ComplianceConfig()),
        )

        response = SessionRead.model_validate(record)

    return response


@router.get(
    "/{session_id}",
    response_model=SessionDetail,
)
def get_session_details(
    session_id: str,
    db: DbSession,
):

    record = get_session_or_404(db, session_id)

    statistics = db.get(
        SessionStatistics,
        session_id,
    )

    incident_count = db.scalar(
        select(func.count())
        .select_from(IncidentRecord)
        .where(IncidentRecord.session_id == session_id)
    )

    return {
        "session": record,
        "statistics": statistics,
        "incident_count": incident_count or 0,
    }


@router.post(
    "/{session_id}/terminate",
    response_model=SessionRead,
)
def terminate_session(
    session_id: str,
    db: DbSession,
):

    with db.begin():

        record = get_session_or_404(db, session_id)

        if record.status == "running":
            raise HTTPException(
                status_code=409,
                detail=(
                    "Stop the running monitoring process "
                    "to finalize this session safely."
                ),
            )

        if record.status == "created":

            repository = MonitoringRepository(db)

            record = repository.finish_session(
                session_id,
                end_reason="cancelled_before_start",
                status="interrupted",
            )

        response = SessionRead.model_validate(record)

    return response