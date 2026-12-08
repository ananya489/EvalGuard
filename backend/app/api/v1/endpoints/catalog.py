import uuid

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.constants.experiment import ExperimentStatus
from app.db.session import get_db
from app.schemas.catalog import DatasetSummaryList, ExperimentOverviewList
from app.security.deps import get_principal, project_scope
from app.security.keys import Principal
from app.services.catalog_service import CatalogService


router = APIRouter(tags=["Catalog"])

PrincipalDep = Annotated[Principal, Depends(get_principal)]


def get_catalog_service(db: Session = Depends(get_db)) -> CatalogService:
    return CatalogService(db)


CatalogServiceDep = Annotated[CatalogService, Depends(get_catalog_service)]


@router.get("/datasets", response_model=DatasetSummaryList)
def list_all_datasets(
    service: CatalogServiceDep,
    principal: PrincipalDep,
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    project_id: uuid.UUID | None = None,
):
    """Datasets across projects (scoped keys see their project only)."""

    return service.list_datasets(limit, offset, project_scope(principal, project_id))


@router.get("/experiments", response_model=ExperimentOverviewList)
def list_all_experiments(
    service: CatalogServiceDep,
    principal: PrincipalDep,
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    project_id: uuid.UUID | None = None,
    status: ExperimentStatus | None = None,
):
    """Experiments across projects with models, dataset version and job progress."""

    return service.list_experiments(limit, offset, project_scope(principal, project_id), status)
