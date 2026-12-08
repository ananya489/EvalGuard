import uuid

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.constants.job import JobStatus
from app.db.session import get_db
from app.schemas.analytics import (
    ExperimentSummaryResponse,
    ResultListResponse,
)
from app.services.analytics_service import AnalyticsService


router = APIRouter(tags=["Results"])


def get_analytics_service(
    db: Session = Depends(get_db),
) -> AnalyticsService:

    return AnalyticsService(db)


AnalyticsServiceDep = Annotated[
    AnalyticsService,
    Depends(get_analytics_service),
]


@router.get(
    "/experiments/{experiment_id}/results",
    response_model=ResultListResponse,
)
def list_results(
    experiment_id: uuid.UUID,
    service: AnalyticsServiceDep,
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    experiment_model_id: uuid.UUID | None = None,
    status: JobStatus | None = None,
):

    return service.list_results(
        experiment_id=experiment_id,
        limit=limit,
        offset=offset,
        experiment_model_id=experiment_model_id,
        status=status,
    )


@router.get(
    "/experiments/{experiment_id}/summary",
    response_model=ExperimentSummaryResponse,
)
def get_summary(
    experiment_id: uuid.UUID,
    service: AnalyticsServiceDep,
):

    return service.summary(experiment_id)


@router.get(
    "/experiments/{experiment_id}/results/export",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/csv": {}}}},
)
def export_results(
    experiment_id: uuid.UUID,
    service: AnalyticsServiceDep,
    experiment_model_id: uuid.UUID | None = None,
    status: JobStatus | None = None,
):

    rows = service.export_csv(
        experiment_id=experiment_id,
        experiment_model_id=experiment_model_id,
        status=status,
    )

    # Pull the header now so a missing experiment returns 404, not a
    # half-written stream.
    header = next(rows)

    def stream():
        yield header
        yield from rows

    return StreamingResponse(
        stream(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": (
                f'attachment; filename="experiment-{experiment_id}-results.csv"'
            ),
        },
    )
