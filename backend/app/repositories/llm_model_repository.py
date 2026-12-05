import uuid

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.llm_model import LLMModel

from app.schemas.llm_model import (
    LLMModelCreate,
    LLMModelUpdate,
    LLMProvider,
)


class LLMModelRepository:

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        data: LLMModelCreate,
    ) -> LLMModel:

        model = LLMModel(
            **data.model_dump()
        )

        self.db.add(model)
        self.db.flush()
        self.db.refresh(model)

        return model

    def get_by_id(
        self,
        model_id: uuid.UUID,
    ) -> LLMModel | None:

        return self.db.get(
            LLMModel,
            model_id,
        )

    def get_by_provider_identifier(
        self,
        provider: LLMProvider,
        model_identifier: str,
    ) -> LLMModel | None:

        statement = select(LLMModel).where(
            LLMModel.provider == provider,
            LLMModel.model_identifier == model_identifier,
        )

        return self.db.execute(
            statement
        ).scalar_one_or_none()

    def list(
        self,
        limit: int = 10,
        offset: int = 0,
        provider: LLMProvider | None = None,
        is_active: bool | None = None,
    ) -> list[LLMModel]:

        statement = select(LLMModel)

        if provider is not None:
            statement = statement.where(
                LLMModel.provider == provider
            )

        if is_active is not None:
            statement = statement.where(
                LLMModel.is_active == is_active
            )

        statement = (
            statement
            .order_by(
                LLMModel.created_at.desc(),
                LLMModel.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )

        return list(
            self.db.scalars(statement).all()
        )

    def count(
        self,
        provider: LLMProvider | None = None,
        is_active: bool | None = None,
    ) -> int:

        statement = (
            select(func.count())
            .select_from(LLMModel)
        )

        if provider is not None:
            statement = statement.where(
                LLMModel.provider == provider
            )

        if is_active is not None:
            statement = statement.where(
                LLMModel.is_active == is_active
            )

        return self.db.execute(
            statement
        ).scalar_one()

    def update(
        self,
        model: LLMModel,
        data: LLMModelUpdate,
    ) -> LLMModel:

        update_data = data.model_dump(
            exclude_unset=True
        )

        for field, value in update_data.items():
            setattr(model, field, value)

        self.db.flush()
        self.db.refresh(model)

        return model