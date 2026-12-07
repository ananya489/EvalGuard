from uuid import uuid4

import pytest

from app.core.exceptions import (
    ResourceNotFoundError,
    ConflictError,
)

from app.constants.experiment import ExperimentStatus

from app.schemas.experiment import (
    ExperimentCreate,
    ExperimentUpdate,
)

from app.services.experiment_service import ExperimentService


def test_create_experiment(created_experiment):

    assert created_experiment.status == ExperimentStatus.DRAFT
    assert created_experiment.test_case_count == 2
    assert created_experiment.total_tasks == 2
    assert len(created_experiment.models) == 1


def test_missing_project(db_session, experiment_payload):

    service = ExperimentService(db_session)

    with pytest.raises(ResourceNotFoundError):
        service.create_experiment(
            uuid4(),
            ExperimentCreate(**experiment_payload),
        )


def test_missing_dataset_version(
    db_session,
    experiment_resources,
    experiment_payload,
):

    service = ExperimentService(db_session)

    experiment_payload["dataset_version_id"] = uuid4()

    with pytest.raises(ResourceNotFoundError):
        service.create_experiment(
            experiment_resources["project"].id,
            ExperimentCreate(**experiment_payload),
        )


def test_inactive_model(
    db_session,
    experiment_resources,
    experiment_payload,
):

    model = experiment_resources["model"]

    model.is_active = False

    db_session.commit()

    service = ExperimentService(db_session)

    with pytest.raises(ConflictError):
        service.create_experiment(
            experiment_resources["project"].id,
            ExperimentCreate(**experiment_payload),
        )


def test_snapshot_preservation(
    db_session,
    experiment_resources,
    created_experiment,
):

    model = experiment_resources["model"]

    model.default_temperature = 0.9

    db_session.commit()

    service = ExperimentService(db_session)

    result = service.get_experiment_detail(
        created_experiment.id
    )

    assert result.models[0].temperature == 0.3


def test_model_parameter_override(
    db_session,
    experiment_resources,
    experiment_payload,
):

    experiment_payload["models"][0]["temperature"] = 0.0

    service = ExperimentService(db_session)

    result = service.create_experiment(
        experiment_resources["project"].id,
        ExperimentCreate(**experiment_payload),
    )

    assert result.models[0].temperature == 0.0


def test_update_draft(db_session, created_experiment):

    service = ExperimentService(db_session)

    result = service.update_experiment(
        created_experiment.id,
        ExperimentUpdate(name="Updated Experiment"),
    )

    assert result.name == "Updated Experiment"


def test_cancel_experiment(db_session, created_experiment):

    service = ExperimentService(db_session)

    result = service.cancel_experiment(
        created_experiment.id
    )

    assert result.status == ExperimentStatus.CANCELLED
    assert result.completed_at is not None


def test_idempotent_cancellation(
    db_session,
    created_experiment,
):

    service = ExperimentService(db_session)

    first = service.cancel_experiment(created_experiment.id)
    second = service.cancel_experiment(created_experiment.id)

    assert first.completed_at == second.completed_at


def test_cancelled_experiment_restrictions(
    db_session,
    created_experiment,
):

    service = ExperimentService(db_session)

    service.cancel_experiment(created_experiment.id)

    with pytest.raises(ConflictError):
        service.update_experiment(
            created_experiment.id,
            ExperimentUpdate(name="Invalid Update"),
        )

    with pytest.raises(ConflictError):
        service.delete_experiment(created_experiment.id)


def test_transaction_rollback(
    db_session,
    experiment_resources,
    experiment_payload,
    monkeypatch,
):

    service = ExperimentService(db_session)

    project_id = experiment_resources["project"].id

    def simulate_failure(models):
        raise RuntimeError("Simulated snapshot failure")

    monkeypatch.setattr(
        service.model_repository,
        "bulk_create",
        simulate_failure,
    )

    with pytest.raises(RuntimeError):
        service.create_experiment(
            project_id,
            ExperimentCreate(**experiment_payload),
        )

    assert service.repository.count(project_id) == 0