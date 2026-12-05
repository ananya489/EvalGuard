from app.repositories.llm_model_repository import (
    LLMModelRepository,
)

from app.schemas.llm_model import (
    LLMModelCreate,
    LLMModelUpdate,
)


def create_data(
    provider="ollama",
    identifier="test-model",
):

    return LLMModelCreate(
        name="Test Model",
        provider=provider,
        model_identifier=identifier,
    )


def test_create_model(db_session):

    repository = LLMModelRepository(db_session)

    model = repository.create(create_data())

    assert model.id is not None
    assert model.provider == "ollama"


def test_get_model_by_id(db_session):

    repository = LLMModelRepository(db_session)

    model = repository.create(create_data())

    retrieved = repository.get_by_id(model.id)

    assert retrieved.id == model.id


def test_get_by_provider_identifier(db_session):

    repository = LLMModelRepository(db_session)

    model = repository.create(create_data())

    retrieved = (
        repository.get_by_provider_identifier(
            "ollama",
            "test-model",
        )
    )

    assert retrieved.id == model.id


def test_filter_models(db_session):

    repository = LLMModelRepository(db_session)

    repository.create(
        create_data("ollama", "model-a")
    )

    repository.create(
        create_data("groq", "model-b")
    )

    models = repository.list(
        provider="ollama"
    )

    assert len(models) == 1
    assert models[0].provider == "ollama"


def test_count_models(db_session):

    repository = LLMModelRepository(db_session)

    repository.create(
        create_data("ollama", "model-a")
    )

    repository.create(
        create_data("ollama", "model-b")
    )

    assert repository.count(
        provider="ollama"
    ) == 2


def test_pagination(db_session):

    repository = LLMModelRepository(db_session)

    for index in range(3):

        repository.create(
            create_data(
                "ollama",
                f"model-{index}",
            )
        )

    models = repository.list(
        limit=2,
        offset=0,
    )

    assert len(models) == 2


def test_update_model(db_session):

    repository = LLMModelRepository(db_session)

    model = repository.create(create_data())

    updated = repository.update(
        model,
        LLMModelUpdate(
            default_temperature=0.7
        ),
    )

    assert updated.default_temperature == 0.7