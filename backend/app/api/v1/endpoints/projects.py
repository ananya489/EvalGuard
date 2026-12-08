
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.security.deps import get_principal, project_scope
from app.security.keys import Principal
from app.db.session import get_db
from app.services import ProjectService
from app.schemas.project import (
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse,
    ProjectListResponse,
)


router = APIRouter(
    prefix="/projects",
    tags=["Projects"]
)


def get_project_service(
    db: Annotated[Session, Depends(get_db)]
) -> ProjectService:

    return ProjectService(db)


ProjectServiceDep = Annotated[
    ProjectService,
    Depends(get_project_service)
]


@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new project"
)
def create_project(
    data: ProjectCreate,
    service: ProjectServiceDep
):

    return service.create_project(data)


@router.get(
    "",
    response_model=ProjectListResponse,
    summary="List all projects"
)
def list_projects(
    service: ProjectServiceDep,
    principal: Annotated[Principal, Depends(get_principal)],
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
    offset: Annotated[int, Query(ge=0)] = 0
):

    if not principal.is_admin:
        # Project-scoped keys see only their own project.
        project = service.get_project(principal.project_id)
        return ProjectListResponse(
            items=[project] if offset == 0 else [],
            total=1,
            limit=limit,
            offset=offset,
        )

    return service.list_projects(
        limit=limit,
        offset=offset
    )


@router.get(
    "/{project_id}",
    response_model=ProjectResponse,
    summary="Get a project by ID"
)
def get_project(
    project_id: UUID,
    service: ProjectServiceDep
):

    return service.get_project(project_id)


@router.patch(
    "/{project_id}",
    response_model=ProjectResponse,
    summary="Update an existing project"
)
def update_project(
    project_id: UUID,
    data: ProjectUpdate,
    service: ProjectServiceDep
):

    return service.update_project(
        project_id,
        data
    )


@router.delete(
    "/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete a project"
)
def delete_project(
    project_id: UUID,
    service: ProjectServiceDep
):

    service.delete_project(project_id)

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )
