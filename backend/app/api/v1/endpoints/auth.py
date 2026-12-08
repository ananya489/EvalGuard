import uuid

from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.security.deps import get_principal
from app.security.keys import (
    ApiKeyCreate,
    ApiKeyCreated,
    ApiKeyResponse,
    ApiKeyService,
    Principal,
)


router = APIRouter(tags=["Authentication"])

PrincipalDep = Annotated[Principal, Depends(get_principal)]


class PrincipalResponse(BaseModel):

    key_id: uuid.UUID | None
    name: str
    role: str
    project_id: uuid.UUID | None


def get_key_service(db: Session = Depends(get_db)) -> ApiKeyService:
    return ApiKeyService(db)


KeyServiceDep = Annotated[ApiKeyService, Depends(get_key_service)]


@router.get("/auth/me", response_model=PrincipalResponse)
def who_am_i(principal: PrincipalDep):
    """Describe the calling key (used by the dashboard to validate keys)."""

    return PrincipalResponse(
        key_id=principal.key_id,
        name=principal.name,
        role=principal.role,
        project_id=principal.project_id,
    )


# The routes below are admin-only (enforced by authorize_request).

@router.get("/api-keys", response_model=list[ApiKeyResponse])
def list_keys(service: KeyServiceDep, project_id: uuid.UUID | None = None):
    return service.list(project_id)


@router.post("/api-keys", response_model=ApiKeyCreated, status_code=status.HTTP_201_CREATED)
def create_key(data: ApiKeyCreate, service: KeyServiceDep, principal: PrincipalDep):
    """Create a key. The plaintext key is only included in this response."""

    return service.create(data, actor=principal)


@router.post("/api-keys/{key_id}/revoke", response_model=ApiKeyResponse)
def revoke_key(key_id: uuid.UUID, service: KeyServiceDep, principal: PrincipalDep):
    return service.revoke(key_id, actor=principal)
