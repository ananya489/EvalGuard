
from uuid import UUID

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError, IntegrityError

from app.services.activity import record_event
from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.core.logging import get_logger
from app.models.project import Project
from app.repositories import ProjectRepository
from app.schemas.project import (
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse,
    ProjectListResponse,
)

logger = get_logger(__name__)


class ProjectService:

    def __init__(self, db: Session):
        self.db = db
        self.repository = ProjectRepository(db)

    def create_project(self, data: ProjectCreate) -> Project:

        try:
            project = self.repository.create(data)

            record_event(
                self.db, event_type="project", action="created",
                resource_type="project", resource_id=project.id,
                project_id=project.id,
                message=f'Project "{project.name}" created',
            )

            self.db.commit()

        except SQLAlchemyError:
            self.db.rollback()
            logger.exception("Failed to create project")
            raise

        logger.info("Project created: %s", project.id)

        return project

    def get_project(self, project_id: UUID) -> Project:

        project = self.repository.get_by_id(project_id)

        if project is None:
            raise ResourceNotFoundError(
                f"Project with ID {project_id} not found"
            )

        return project

    def list_projects(
        self,
        limit: int = 10,
        offset: int = 0
    ) -> ProjectListResponse:

        projects = self.repository.get_all(
            limit=limit,
            offset=offset
        )

        total = self.repository.count()

        return ProjectListResponse(
            items=[
                ProjectResponse.model_validate(project)
                for project in projects
            ],
            total=total,
            limit=limit,
            offset=offset
        )

    def update_project(
        self,
        project_id: UUID,
        data: ProjectUpdate
    ) -> Project:

        try:
            project = self.get_project(project_id)

            updated_project = self.repository.update(
                project,
                data
            )

            record_event(
                self.db, event_type="project", action="updated",
                resource_type="project", resource_id=project_id,
                project_id=project_id,
                message=f'Project "{updated_project.name}" updated',
                details={"fields": sorted(data.model_dump(exclude_unset=True))},
            )

            self.db.commit()

        except SQLAlchemyError:
            self.db.rollback()
            logger.exception(
                "Failed to update project: %s",
                project_id
            )
            raise

        logger.info("Project updated: %s", project_id)

        return updated_project

    def delete_project(self, project_id):
        try:
            project = self.get_project(project_id)
            record_event(
                self.db, event_type="project", action="deleted",
                resource_type="project", resource_id=project.id,
                project_id=project.id,
                message=f'Project "{project.name}" deleted',
            )
            self.repository.delete(project)
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            if getattr(exc.orig, "sqlstate", None) == "23503":
                raise ConflictError(
                    "Cannot delete a project containing datasets "
                    "or other dependent resources"
                ) from exc
            raise
        except Exception:
            self.db.rollback()
            raise
