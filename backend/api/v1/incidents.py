from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from backend.db.database import get_db

from backend.db.models import (
    IncidentRecord,
    IncidentEvidence,
    utc_now,
)

from backend.schemas.incidents import (
    Category,
    IncidentStatus,
    ReviewStatus,
    ClosureReason,
    IncidentPage,
    IncidentRead,
    IncidentDetail,
    IncidentReview,
)


router = APIRouter(
    prefix="/incidents",
    tags=["Incidents"],
)

DbSession = Annotated[Session, Depends(get_db)]


def get_incident_or_404(
    db: Session,
    incident_id: str,
):

    record = db.get(
        IncidentRecord,
        incident_id,
    )

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Incident not found",
        )

    return record


@router.get("", response_model=IncidentPage)
def list_incidents(
    db: DbSession,
    session_id: str | None = None,
    category: Category | None = None,
    status: IncidentStatus | None = None,
    review_status: ReviewStatus | None = None,
    closure_reason: ClosureReason | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):

    filters = []

    fields = {
        "session_id": session_id,
        "category": category,
        "status": status,
        "review_status": review_status,
        "closure_reason": closure_reason,
    }

    for field, value in fields.items():

        if value is not None:
            filters.append(
                getattr(IncidentRecord, field) == value
            )

    total = db.scalar(
        select(func.count())
        .select_from(IncidentRecord)
        .where(*filters)
    )

    records = db.scalars(
        select(IncidentRecord)
        .where(*filters)
        .order_by(
            IncidentRecord.recorded_at_utc.desc(),
            IncidentRecord.incident_id.desc(),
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


@router.get(
    "/{incident_id}",
    response_model=IncidentDetail,
)
def get_incident_details(
    incident_id: str,
    db: DbSession,
):

    record = get_incident_or_404(
        db,
        incident_id,
    )

    evidence = db.scalars(
        select(IncidentEvidence)
        .where(
            IncidentEvidence.incident_id == incident_id
        )
        .order_by(
            IncidentEvidence.created_at_utc
        )
    ).all()

    return {
        "incident": record,
        "evidence": evidence,
    }


@router.patch(
    "/{incident_id}/review",
    response_model=IncidentRead,
)
def review_incident(
    incident_id: str,
    payload: IncidentReview,
    db: DbSession,
):

    with db.begin():

        record = get_incident_or_404(
            db,
            incident_id,
        )

        changed = (
            record.review_status != payload.review_status
            or record.review_notes != payload.review_notes
        )

        if changed:

            record.review_status = payload.review_status
            record.review_notes = payload.review_notes

            record.reviewed_at_utc = (
                None
                if payload.review_status == "pending"
                else utc_now()
            )

            db.flush()

        response = IncidentRead.model_validate(
            record
        )

    return response