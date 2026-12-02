
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.project import Project
from app.schemas.project import ProjectCreate, ProjectUpdate


class ProjectRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, data: ProjectCreate) -> Project:

        project = Project(**data.model_dump())

        self.db.add(project)
        self.db.flush()
        self.db.refresh(project)

        return project

    def get_by_id(self, project_id: UUID) -> Project | None:

        return self.db.get(Project, project_id)

    def get_all(
        self,
        limit: int = 10,
        offset: int = 0
    ) -> list[Project]:

        statement = (
            select(Project)
            .order_by(
                Project.created_at.desc(),
                Project.id.desc()
            )
            .offset(offset)
            .limit(limit)
        )

        return list(self.db.scalars(statement).all())

    def count(self) -> int:

        statement = select(func.count()).select_from(Project)

        return self.db.execute(statement).scalar_one()

    def update(
        self,
        project: Project,
        data: ProjectUpdate
    ) -> Project:

        update_data = data.model_dump(exclude_unset=True)

        for field, value in update_data.items():
            setattr(project, field, value)

        self.db.flush()
        self.db.refresh(project)

        return project

    def delete(self, project: Project) -> None:

        self.db.delete(project)
        self.db.flush()
