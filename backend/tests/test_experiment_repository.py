from uuid import uuid4

from app.constants.experiment import ExperimentStatus

from app.repositories.experiment_repository import (
    ExperimentRepository,
)

from app.repositories.experiment_model_repository import (
    ExperimentModelRepository,
)

from app.schemas.experiment import ExperimentUpdate


def test_get_experiment(db_session, created_experiment):

    repository = ExperimentRepository(db_session)

    result = repository.get_by_id(created_experiment.id)

    assert result is not None
    assert result.name == created_experiment.name


def test_missing_experiment(db_session):

    repository = ExperimentRepository(db_session)

    assert repository.get_by_id(uuid4()) is None


def test_get_for_update(db_session, created_experiment):

    repository = ExperimentRepository(db_session)

    result = repository.get_for_update(
        created_experiment.id
    )

    assert result.id == created_experiment.id


def test_list_experiments(db_session, created_experiment):

    repository = ExperimentRepository(db_session)

    results = repository.list(
        project_id=created_experiment.project_id
    )

    assert len(results) == 1


def test_status_filter(db_session, created_experiment):

    repository = ExperimentRepository(db_session)

    results = repository.list(
        project_id=created_experiment.project_id,
        status=ExperimentStatus.COMPLETED,
    )

    assert results == []


def test_count_experiments(db_session, created_experiment):

    repository = ExperimentRepository(db_session)

    assert repository.count(
        created_experiment.project_id
    ) == 1


def test_update_experiment(db_session, created_experiment):

    repository = ExperimentRepository(db_session)

    experiment = repository.get_by_id(
        created_experiment.id
    )

    updated = repository.update(
        experiment,
        ExperimentUpdate(name="Updated Experiment"),
    )

    assert updated.name == "Updated Experiment"


def test_model_snapshots(db_session, created_experiment):

    repository = ExperimentModelRepository(db_session)

    models = repository.list_by_experiment(
        created_experiment.id
    )

    assert len(models) == 1
    assert models[0].temperature == 0.3

    assert repository.count_by_experiment(
        created_experiment.id
    ) == 1

    assert repository.get_by_id(models[0].id) is not None


def test_delete_experiment(db_session, created_experiment):

    repository = ExperimentRepository(db_session)

    model_repository = ExperimentModelRepository(db_session)

    experiment = repository.get_by_id(
        created_experiment.id
    )

    repository.delete(experiment)

    assert repository.get_by_id(
        created_experiment.id
    ) is None

    assert model_repository.count_by_experiment(
        created_experiment.id
    ) == 0