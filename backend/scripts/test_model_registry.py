from decimal import Decimal

from app.db.session import SessionLocal

from app.schemas.llm_model import (
    LLMModelCreate,
    LLMModelUpdate,
    LLMModelResponse,
)

from app.services.llm_model_service import (
    LLMModelService,
)

from app.core.exceptions import ConflictError


def main():

    with SessionLocal() as db:

        service = LLMModelService(db)

        data = LLMModelCreate(
            name="Local Qwen 7B",
            provider="ollama",
            model_identifier="qwen2.5:7b",
            description="Local model for EvalGuard",
            default_temperature=0.2,
            default_max_tokens=1024,
            timeout_seconds=60,
            input_cost_per_million=Decimal("0"),
            output_cost_per_million=Decimal("0"),
        )

        print("\n--- REGISTER MODEL ---")

        existing = (
            service.repository.get_by_provider_identifier(
                provider=data.provider,
                model_identifier=data.model_identifier,
            )
        )

        if existing is None:

            model = service.create_model(data)

        else:

            model = existing

            print("Model already registered; reusing it.")

        model_id = model.id

        print(
            LLMModelResponse.model_validate(
                model
            ).model_dump_json(indent=2)
        )

        print("\n--- DUPLICATE REGISTRATION ---")

        try:

            service.create_model(data)

        except ConflictError:

            print("Duplicate correctly rejected")

        else:

            raise AssertionError(
                "Duplicate registration was accepted"
            )

        print("\n--- GET MODEL ---")

        model = service.get_model(model_id)

        print(model.name)

        print("\n--- UPDATE MODEL ---")

        model = service.update_model(
            model_id=model_id,
            data=LLMModelUpdate(
                default_temperature=0.3
            ),
        )

        print(
            "Updated temperature:",
            model.default_temperature,
        )

        print("\n--- LIST MODELS ---")

        result = service.list_models(
            provider="ollama",
            limit=10,
            offset=0,
        )

        print(
            result.model_dump_json(indent=2)
        )

        print("\n--- DEACTIVATE MODEL ---")

        model = service.deactivate_model(model_id)

        print("Active:", model.is_active)

        print("\n--- INACTIVE MODEL INFERENCE ---")

        try:

            service.generate(
                model_id=model_id,
                prompt="What is TCP?",
            )

        except ConflictError:

            print("Inactive model inference rejected")

        else:

            raise AssertionError(
                "Inactive model inference was allowed"
            )

        finally:

            print("\n--- ACTIVATE MODEL ---")

            model = service.activate_model(model_id)

            print("Active:", model.is_active)

        print("\n--- DATABASE-DRIVEN INFERENCE ---")

        response = service.generate(
            model_id=model_id,
            prompt="What is TCP?",
            system_prompt="Answer in one concise sentence.",
        )

        print(
            response.model_dump_json(indent=2)
        )


if __name__ == "__main__":
    main()