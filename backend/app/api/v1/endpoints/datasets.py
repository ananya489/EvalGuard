import uuid

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Query,
    Response,
    UploadFile,
    status,
)

from sqlalchemy.orm import Session

from app.db.session import get_db

from app.schemas.dataset import (
    DatasetCreate,
    DatasetUpdate,
    DatasetResponse,
    DatasetListResponse,
)

from app.schemas.dataset_version import (
    DatasetVersionResponse,
    DatasetVersionListResponse,
)

from app.schemas.test_case import (
    TestCaseListResponse,
)

from app.datasets.validators import (
    MAX_FILE_SIZE,
    validate_file_size,
)

from app.services.dataset_service import DatasetService


router = APIRouter(tags=["Datasets"])


def get_dataset_service(
    db: Session = Depends(get_db),
) -> DatasetService:

    return DatasetService(db)


ServiceDependency = Annotated[
    DatasetService,
    Depends(get_dataset_service),
]


# ---------------------------------
# Create dataset
# ---------------------------------

@router.post(
    "/projects/{project_id}/datasets",
    response_model=DatasetResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_dataset(
    project_id: uuid.UUID,
    data: DatasetCreate,
    service: ServiceDependency,
):

    return service.create_dataset(
        project_id=project_id,
        data=data,
    )


# ---------------------------------
# List project datasets
# ---------------------------------

@router.get(
    "/projects/{project_id}/datasets",
    response_model=DatasetListResponse,
)
def list_datasets(
    project_id: uuid.UUID,
    service: ServiceDependency,
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):

    return service.list_datasets(
        project_id=project_id,
        limit=limit,
        offset=offset,
    )


# ---------------------------------
# Get dataset
# ---------------------------------

@router.get(
    "/datasets/{dataset_id}",
    response_model=DatasetResponse,
)
def get_dataset(
    dataset_id: uuid.UUID,
    service: ServiceDependency,
):

    return service.get_dataset(dataset_id)


# ---------------------------------
# Update dataset
# ---------------------------------

@router.patch(
    "/datasets/{dataset_id}",
    response_model=DatasetResponse,
)
def update_dataset(
    dataset_id: uuid.UUID,
    data: DatasetUpdate,
    service: ServiceDependency,
):

    return service.update_dataset(
        dataset_id=dataset_id,
        data=data,
    )


# ---------------------------------
# Delete dataset
# ---------------------------------

@router.delete(
    "/datasets/{dataset_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_dataset(
    dataset_id: uuid.UUID,
    service: ServiceDependency,
):

    service.delete_dataset(dataset_id)

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )


# ---------------------------------
# Upload dataset version
# ---------------------------------

@router.post(
    "/datasets/{dataset_id}/versions",
    response_model=DatasetVersionResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_dataset_version(
    dataset_id: uuid.UUID,
    service: ServiceDependency,
    file: UploadFile = File(...),
    notes: str | None = Form(
        default=None,
        max_length=2000,
    ),
):

    try:

        content = file.file.read(
            MAX_FILE_SIZE + 1
        )

        validate_file_size(content)

        return service.upload_version(
            dataset_id=dataset_id,
            filename=file.filename or "",
            content=content,
            notes=notes.strip() if notes else None,
        )

    finally:

        file.file.close()


# ---------------------------------
# List dataset versions
# ---------------------------------

@router.get(
    "/datasets/{dataset_id}/versions",
    response_model=DatasetVersionListResponse,
)
def list_dataset_versions(
    dataset_id: uuid.UUID,
    service: ServiceDependency,
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):

    return service.list_versions(
        dataset_id=dataset_id,
        limit=limit,
        offset=offset,
    )


# ---------------------------------
# Get specific dataset version
# ---------------------------------

@router.get(
    "/datasets/{dataset_id}/versions/{version_id}",
    response_model=DatasetVersionResponse,
)
def get_dataset_version(
    dataset_id: uuid.UUID,
    version_id: uuid.UUID,
    service: ServiceDependency,
):

    return service.get_version(
        dataset_id=dataset_id,
        version_id=version_id,
    )


# ---------------------------------
# List test cases
# ---------------------------------

@router.get(
    "/datasets/{dataset_id}/versions/"
    "{version_id}/test-cases",
    response_model=TestCaseListResponse,
)
def list_test_cases(
    dataset_id: uuid.UUID,
    version_id: uuid.UUID,
    service: ServiceDependency,
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):

    return service.list_test_cases(
        dataset_id=dataset_id,
        version_id=version_id,
        limit=limit,
        offset=offset,
    )