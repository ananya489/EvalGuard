"""Database-level invariants of the evaluation_jobs table."""

import uuid

import pytest

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.models.dataset_version import DatasetVersion
from app.models.evaluation_job import EvaluationJob
from app.models.experiment_model import ExperimentModel
from app.models.test_case import TestCase as DatasetCase
from app.schemas.experiment import ExperimentCreate
from app.services.experiment_service import ExperimentService


def _first_case(db_session, version_id):

    return (
        db_session.query(DatasetCase)
        .filter(DatasetCase.dataset_version_id == version_id)
        .order_by(DatasetCase.position)
        .first()
    )


def _snapshot(db_session, experiment_id):

    return (
        db_session.query(ExperimentModel)
        .filter(ExperimentModel.experiment_id == experiment_id)
        .first()
    )


def _job(experiment, snapshot, case, **overrides):

    values = dict(
        experiment_id=experiment.id,
        experiment_model_id=snapshot.id,
        test_case_id=case.id,
        dataset_version_id=experiment.dataset_version_id,
        max_attempts=3,
    )
    values.update(overrides)

    return EvaluationJob(**values)


def _assert_rejected(db_session, job):

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(job)
            db_session.flush()


def test_valid_job_inserts(db_session, created_experiment):

    case = _first_case(db_session, created_experiment.dataset_version_id)
    snapshot = _snapshot(db_session, created_experiment.id)

    job = _job(created_experiment, snapshot, case)

    db_session.add(job)
    db_session.flush()
    db_session.refresh(job)

    assert job.status == "queued"
    assert job.attempt_count == 0
    assert job.priority == 0


def test_duplicate_job_identity_rejected(db_session, created_experiment):

    case = _first_case(db_session, created_experiment.dataset_version_id)
    snapshot = _snapshot(db_session, created_experiment.id)

    db_session.add(_job(created_experiment, snapshot, case))
    db_session.flush()

    _assert_rejected(
        db_session,
        _job(created_experiment, snapshot, case),
    )


def test_test_case_from_other_version_rejected(
    db_session,
    experiment_resources,
    created_experiment,
):

    other_version = DatasetVersion(
        dataset_id=experiment_resources["dataset"].id,
        version_number=2,
        source_format="json",
        checksum="b" * 64,
        test_case_count=1,
    )
    db_session.add(other_version)
    db_session.flush()

    foreign_case = DatasetCase(
        dataset_version_id=other_version.id,
        input="Foreign question",
        expected_output="Foreign answer",
        position=1,
    )
    db_session.add(foreign_case)
    db_session.flush()

    snapshot = _snapshot(db_session, created_experiment.id)

    _assert_rejected(
        db_session,
        _job(created_experiment, snapshot, foreign_case),
    )

    # Spoofing the version id instead must fail against the experiment.
    _assert_rejected(
        db_session,
        _job(
            created_experiment,
            snapshot,
            foreign_case,
            dataset_version_id=other_version.id,
        ),
    )


def test_model_snapshot_from_other_experiment_rejected(
    db_session,
    experiment_resources,
    experiment_payload,
    created_experiment,
):

    other = ExperimentService(db_session).create_experiment(
        project_id=experiment_resources["project"].id,
        data=ExperimentCreate(
            **{**experiment_payload, "name": "Other Experiment"}
        ),
    )

    case = _first_case(db_session, created_experiment.dataset_version_id)
    foreign_snapshot = _snapshot(db_session, other.id)

    _assert_rejected(
        db_session,
        _job(created_experiment, foreign_snapshot, case),
    )


@pytest.mark.parametrize(
    "overrides",
    [
        {"status": "running"},
        {
            "status": "running",
            "worker_id": "w1",
            "lease_token": uuid.uuid4(),
            "lease_expires_at": func.now(),
            "attempt_count": 0,
        },
        {"worker_id": "w1"},
        {"lease_token": uuid.uuid4()},
        {"status": "succeeded"},
        {"completed_at": func.now()},
        {"status": "unknown", "completed_at": func.now()},
        {"attempt_count": 4},
        {"attempt_count": -1},
        {"max_attempts": 0},
        {"max_attempts": 11},
        {"priority": 1001},
    ],
)
def test_invalid_job_state_rejected(
    db_session,
    created_experiment,
    overrides,
):

    case = _first_case(db_session, created_experiment.dataset_version_id)
    snapshot = _snapshot(db_session, created_experiment.id)

    _assert_rejected(
        db_session,
        _job(created_experiment, snapshot, case, **overrides),
    )
