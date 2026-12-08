import uuid

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.security.deps import get_principal, project_scope
from app.security.keys import Principal
from app.db.session import get_db
from app.schemas.quality import (
    BaselineResponse,
    BaselineSet,
    GateCheckResponse,
    QualityGateCreate,
    QualityGateListResponse,
    QualityGateResponse,
    QualityGateUpdate,
    RegressionResponse,
)
from app.services.quality_service import QualityService


router = APIRouter(tags=["Quality"])


def get_quality_service(db: Session = Depends(get_db)) -> QualityService:
    return QualityService(db)


QualityServiceDep = Annotated[QualityService, Depends(get_quality_service)]


# Baselines

@router.get("/baselines", response_model=list[BaselineResponse])
def list_baselines(service: QualityServiceDep, principal: Annotated[Principal, Depends(get_principal)]):
    baselines = service.list_baselines()
    if principal.is_admin:
        return baselines
    return [b for b in baselines if b.project_id == principal.project_id]


@router.get("/projects/{project_id}/baseline", response_model=BaselineResponse)
def get_baseline(project_id: uuid.UUID, service: QualityServiceDep):
    return service.get_baseline(project_id)


@router.put("/projects/{project_id}/baseline", response_model=BaselineResponse)
def set_baseline(project_id: uuid.UUID, data: BaselineSet, service: QualityServiceDep):
    return service.set_baseline(project_id, data)


@router.delete("/projects/{project_id}/baseline", status_code=status.HTTP_204_NO_CONTENT)
def clear_baseline(project_id: uuid.UUID, service: QualityServiceDep):
    service.clear_baseline(project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# Regression comparison

@router.get("/regressions/compare", response_model=RegressionResponse)
def compare(baseline_id: uuid.UUID, candidate_id: uuid.UUID, service: QualityServiceDep):
    return service.compare(baseline_id, candidate_id)


# Quality gates

@router.get("/quality-gates", response_model=QualityGateListResponse)
def list_gates(
    service: QualityServiceDep,
    principal: Annotated[Principal, Depends(get_principal)],
    project_id: uuid.UUID | None = None,
):
    return service.list_gates(project_scope(principal, project_id))


@router.post(
    "/projects/{project_id}/quality-gates",
    response_model=QualityGateResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_gate(project_id: uuid.UUID, data: QualityGateCreate, service: QualityServiceDep):
    return service.create_gate(project_id, data)


@router.patch("/quality-gates/{gate_id}", response_model=QualityGateResponse)
def update_gate(gate_id: uuid.UUID, data: QualityGateUpdate, service: QualityServiceDep):
    return service.update_gate(gate_id, data)


@router.delete("/quality-gates/{gate_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_gate(gate_id: uuid.UUID, service: QualityServiceDep):
    service.delete_gate(gate_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/experiments/{experiment_id}/gate-check",
    response_model=GateCheckResponse,
    responses={412: {"model": GateCheckResponse, "description": "Gates failed (strict mode)"}},
)
def gate_check(
    experiment_id: uuid.UUID,
    service: QualityServiceDep,
    strict: bool = False,
    record: bool = True,
):
    """Evaluate enabled gates. With ``strict=true`` a failure returns HTTP 412
    (same body), so CI can use ``curl --fail``. ``record=false`` skips the
    activity event (used by dashboard previews)."""

    check = service.gate_check(experiment_id, record=record)

    if strict and not check.passed:
        return JSONResponse(status_code=412, content=jsonable_encoder(check))

    return check
