import uuid

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    Query,
    Response,
    status,
)

from sqlalchemy.orm import Session

from app.db.session import get_db

from app.constants.experiment import ExperimentStatus

from app.constants.job import JobStatus

from app.services.experiment_service import ExperimentService

from app.schemas.experiment import (
    ExperimentCreate,
    ExperimentUpdate,
    ExperimentDetailResponse,
    ExperimentListResponse,
)

from app.schemas.evaluation_job import (
    EvaluationJobListResponse,
    ExperimentProgressResponse,
)


router = APIRouter(tags=["Experiments"])


def get_experiment_service(
    db: Session = Depends(get_db),
) -> ExperimentService:

    return ExperimentService(db)


ExperimentServiceDep = Annotated[
    ExperimentService,
    Depends(get_experiment_service),
]


@router.post(
    "/projects/{project_id}/experiments",
    response_model=ExperimentDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_experiment(
    project_id: uuid.UUID,
    data: ExperimentCreate,
    service: ExperimentServiceDep,
):

    return service.create_experiment(
        project_id=project_id,
        data=data,
    )


@router.get(
    "/projects/{project_id}/experiments",
    response_model=ExperimentListResponse,
)
def list_experiments(
    project_id: uuid.UUID,
    service: ExperimentServiceDep,
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    status: ExperimentStatus | None = None,
):

    return service.list_experiments(
        project_id=project_id,
        limit=limit,
        offset=offset,
        status=status,
    )


@router.get(
    "/experiments/{experiment_id}",
    response_model=ExperimentDetailResponse,
)
def get_experiment(
    experiment_id: uuid.UUID,
    service: ExperimentServiceDep,
):

    return service.get_experiment_detail(
        experiment_id
    )


@router.patch(
    "/experiments/{experiment_id}",
    response_model=ExperimentDetailResponse,
)
def update_experiment(
    experiment_id: uuid.UUID,
    data: ExperimentUpdate,
    service: ExperimentServiceDep,
):

    return service.update_experiment(
        experiment_id=experiment_id,
        data=data,
    )


@router.delete(
    "/experiments/{experiment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_experiment(
    experiment_id: uuid.UUID,
    service: ExperimentServiceDep,
):

    service.delete_experiment(experiment_id)

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )


@router.post(
    "/experiments/{experiment_id}/cancel",
    response_model=ExperimentDetailResponse,
)
def cancel_experiment(
    experiment_id: uuid.UUID,
    service: ExperimentServiceDep,
):

    return service.cancel_experiment(
        experiment_id
    )


@router.post(
    "/experiments/{experiment_id}/submit",
    response_model=ExperimentDetailResponse,
)
def submit_experiment(
    experiment_id: uuid.UUID,
    service: ExperimentServiceDep,
):

    return service.submit_experiment(
        experiment_id
    )


@router.get(
    "/experiments/{experiment_id}/progress",
    response_model=ExperimentProgressResponse,
)
def get_experiment_progress(
    experiment_id: uuid.UUID,
    service: ExperimentServiceDep,
):

    return service.get_progress(
        experiment_id
    )


@router.get(
    "/experiments/{experiment_id}/jobs",
    response_model=EvaluationJobListResponse,
)
def list_experiment_jobs(
    experiment_id: uuid.UUID,
    service: ExperimentServiceDep,
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    status: JobStatus | None = None,
):

    return service.list_jobs(
        experiment_id=experiment_id,
        limit=limit,
        offset=offset,
        status=status,
    )


@router.post(
    "/experiments/{experiment_id}/rerun",
    response_model=ExperimentDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def rerun_experiment(
    experiment_id: uuid.UUID,
    service: ExperimentServiceDep,
):

    return service.rerun_experiment(experiment_id)
