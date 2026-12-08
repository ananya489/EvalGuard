import uuid

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.services.activity import record_event
from app.core.exceptions import (
    ResourceNotFoundError,
    ConflictError,
)

from app.models.llm_model import LLMModel

from app.repositories.llm_model_repository import (
    LLMModelRepository,
)

from app.schemas.llm_model import (
    LLMModelCreate,
    LLMModelUpdate,
    LLMModelResponse,
    LLMModelListResponse,
    LLMProvider,
)

from app.llm.factory import LLMAdapterFactory

from app.llm.types import (
    LLMRequest,
    LLMResponse,
)

from app.llm.accounting import (
    apply_cost_accounting,
)


class LLMModelService:

    def __init__(self, db: Session) -> None:

        self.db = db

        self.repository = LLMModelRepository(db)

    def create_model(
        self,
        data: LLMModelCreate,
    ) -> LLMModel:

        existing_model = (
            self.repository.get_by_provider_identifier(
                provider=data.provider,
                model_identifier=data.model_identifier,
            )
        )

        if existing_model is not None:

            raise ConflictError(
                "This provider and model identifier "
                "are already registered"
            )

        try:

            model = self.repository.create(data)

            record_event(
                self.db, event_type="model", action="created",
                resource_type="model", resource_id=model.id,
                message=f'Model "{model.name}" registered ({model.provider})',
            )

            self.db.commit()

            return model

        except IntegrityError as exc:

            self.db.rollback()

            diagnostic = getattr(
                exc.orig,
                "diag",
                None,
            )

            constraint_name = getattr(
                diagnostic,
                "constraint_name",
                None,
            )

            if constraint_name == "uq_llm_model_provider_identifier":

                raise ConflictError(
                    "This provider and model identifier "
                    "are already registered"
                ) from exc

            raise

        except SQLAlchemyError:

            self.db.rollback()

            raise

    def get_model(
        self,
        model_id: uuid.UUID,
    ) -> LLMModel:

        model = self.repository.get_by_id(
            model_id
        )

        if model is None:

            raise ResourceNotFoundError(
                "LLM model not found"
            )

        return model

    def list_models(
        self,
        limit: int = 10,
        offset: int = 0,
        provider: LLMProvider | None = None,
        is_active: bool | None = None,
    ) -> LLMModelListResponse:

        models = self.repository.list(
            limit=limit,
            offset=offset,
            provider=provider,
            is_active=is_active,
        )

        total = self.repository.count(
            provider=provider,
            is_active=is_active,
        )

        return LLMModelListResponse(
            items=[
                LLMModelResponse.model_validate(model)
                for model in models
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    def update_model(
        self,
        model_id: uuid.UUID,
        data: LLMModelUpdate,
        action: str = "updated",
    ) -> LLMModel:

        model = self.get_model(model_id)

        try:

            updated_model = self.repository.update(
                model=model,
                data=data,
            )

            record_event(
                self.db, event_type="model", action=action,
                resource_type="model", resource_id=model_id,
                message=f'Model "{updated_model.name}" {action}',
                details={"fields": sorted(data.model_dump(exclude_unset=True))},
            )

            self.db.commit()

            return updated_model

        except SQLAlchemyError:

            self.db.rollback()

            raise

    def deactivate_model(
        self,
        model_id: uuid.UUID,
    ) -> LLMModel:

        return self.update_model(
            model_id=model_id,
            data=LLMModelUpdate(
                is_active=False
            ),
            action="deactivated",
        )

    def activate_model(
        self,
        model_id: uuid.UUID,
    ) -> LLMModel:

        return self.update_model(
            model_id=model_id,
            data=LLMModelUpdate(
                is_active=True
            ),
            action="activated",
        )

    def generate(
        self,
        model_id: uuid.UUID,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        timeout_seconds: int | None = None,
    ) -> LLMResponse:

        model = self.get_model(model_id)

        if not model.is_active:

            raise ConflictError(
                "Cannot execute an inactive LLM model"
            )

        # Copy configuration before external inference.

        provider = model.provider

        model_identifier = model.model_identifier

        input_price = model.input_cost_per_million

        output_price = model.output_cost_per_million

        request = LLMRequest(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=(
                temperature
                if temperature is not None
                else model.default_temperature
            ),
            max_tokens=(
                max_tokens
                if max_tokens is not None
                else model.default_max_tokens
            ),
            timeout_seconds=(
                timeout_seconds
                if timeout_seconds is not None
                else model.timeout_seconds
            ),
        )

        # Release the read transaction before slow inference.
        # This method requires a dedicated session with
        # no unrelated pending writes.

        self.db.rollback()

        adapter = LLMAdapterFactory.create(
            provider=provider,
            model_identifier=model_identifier,
        )

        response = adapter.generate(request)

        return apply_cost_accounting(
            response=response,
            input_cost_per_million=input_price,
            output_cost_per_million=output_price,
        )