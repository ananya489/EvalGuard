import uuid

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.security.deps import get_principal, project_scope
from app.security.keys import Principal
from app.db.session import get_db
from app.schemas.activity import (
    ActivityEventType,
    ActivityListResponse,
    ActivitySeverity,
    ProjectHistoryResponse,
)
from app.services.tracking_service import TrackingService


router = APIRouter(tags=["Tracking"])


def get_tracking_service(db: Session = Depends(get_db)) -> TrackingService:
    return TrackingService(db)


TrackingServiceDep = Annotated[TrackingService, Depends(get_tracking_service)]


@router.get("/activity", response_model=ActivityListResponse)
def list_activity(
    service: TrackingServiceDep,
    principal: Annotated[Principal, Depends(get_principal)],
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    project_id: uuid.UUID | None = None,
    experiment_id: uuid.UUID | None = None,
    event_type: ActivityEventType | None = None,
    severity: ActivitySeverity | None = None,
):

    return service.list_activity(
        limit=limit,
        offset=offset,
        project_id=project_scope(principal, project_id),
        experiment_id=experiment_id,
        event_type=event_type,
        severity=severity,
    )


@router.get(
    "/experiments/{experiment_id}/activity",
    response_model=ActivityListResponse,
)
def experiment_activity(
    experiment_id: uuid.UUID,
    service: TrackingServiceDep,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):

    return service.experiment_activity(experiment_id, limit=limit, offset=offset)


@router.get(
    "/projects/{project_id}/history",
    response_model=ProjectHistoryResponse,
)
def project_history(
    project_id: uuid.UUID,
    service: TrackingServiceDep,
    limit: int = Query(default=20, ge=1, le=100),
    dataset_version_id: uuid.UUID | None = None,
):

    return service.project_history(
        project_id,
        limit=limit,
        dataset_version_id=dataset_version_id,
    )
