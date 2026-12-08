"""Experiment submission, progress, job listing and cancellation."""

from uuid import uuid4

import pytest

from sqlalchemy import func, select

from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.models.evaluation_job import EvaluationJob
from app.schemas.experiment import ExperimentCreate
from app.services.experiment_service import ExperimentService


BASE_URL = "/api/v1"


def _job_count(db_session, experiment_id):

    return db_session.execute(
        select(func.count())
        .select_from(EvaluationJob)
        .where(EvaluationJob.experiment_id == experiment_id)
    ).scalar_one()


# Service

def test_submit_creates_one_job_per_case_and_model(
    db_session,
    created_experiment,
):

    result = ExperimentService(db_session).submit_experiment(
        created_experiment.id
    )

    assert result.status == "queued"
    assert _job_count(db_session, created_experiment.id) == 2


def test_submit_multi_model_experiment(
    db_session,
    experiment_resources,
    experiment_payload,
    second_model,
):

    service = ExperimentService(db_session)

    payload = {
        **experiment_payload,
        "models": [
            {"llm_model_id": str(experiment_resources["model"].id)},
            {"llm_model_id": str(second_model.id)},
        ],
    }

    experiment = service.create_experiment(
        project_id=experiment_resources["project"].id,
        data=ExperimentCreate(**payload),
    )

    service.submit_experiment(experiment.id)

    pairs = db_session.execute(
        select(
            EvaluationJob.experiment_model_id,
            EvaluationJob.test_case_id,
        ).where(EvaluationJob.experiment_id == experiment.id)
    ).all()

    assert experiment.total_tasks == 4
    assert len(pairs) == 4
    assert len(set(pairs)) == 4


def test_submit_twice_rejected(db_session, queued_experiment):

    with pytest.raises(ConflictError):
        ExperimentService(db_session).submit_experiment(
            queued_experiment.id
        )

    assert _job_count(db_session, queued_experiment.id) == 2


def test_submit_cancelled_rejected(db_session, created_experiment):

    service = ExperimentService(db_session)
    service.cancel_experiment(created_experiment.id)

    with pytest.raises(ConflictError):
        service.submit_experiment(created_experiment.id)

    assert _job_count(db_session, created_experiment.id) == 0


def test_submit_missing_experiment(db_session):

    with pytest.raises(ResourceNotFoundError):
        ExperimentService(db_session).submit_experiment(uuid4())


def test_queued_experiment_cannot_be_modified(db_session, queued_experiment):

    service = ExperimentService(db_session)

    with pytest.raises(ConflictError):
        service.delete_experiment(queued_experiment.id)


def test_cancel_queued_experiment_cancels_jobs(db_session, queued_experiment):

    service = ExperimentService(db_session)

    result = service.cancel_experiment(queued_experiment.id)
    progress = service.get_progress(queued_experiment.id)

    assert result.status == "cancelled"
    assert result.completed_at is not None
    assert progress.cancelled == 2
    assert progress.progress_percent == 100.0

    # Repeated cancellation stays a no-op.
    assert service.cancel_experiment(queued_experiment.id).status == "cancelled"


def test_cancel_completed_experiment_rejected(
    db_session,
    queue_service,
    queued_experiment,
):

    for handle in queue_service.claim_jobs("worker-1", limit=2):
        queue_service.complete_job(handle.id, handle.lease_token)

    with pytest.raises(ConflictError):
        ExperimentService(db_session).cancel_experiment(
            queued_experiment.id
        )


def test_progress_tracks_job_states(
    db_session,
    queue_service,
    queued_experiment,
):

    service = ExperimentService(db_session)

    progress = service.get_progress(queued_experiment.id)

    assert progress.total_jobs == 2
    assert progress.queued == 2
    assert progress.progress_percent == 0.0

    first, second = queue_service.claim_jobs("worker-1", limit=2)
    queue_service.complete_job(first.id, first.lease_token)

    progress = service.get_progress(queued_experiment.id)

    assert progress.experiment_status == "running"
    assert progress.running == 1
    assert progress.succeeded == 1
    assert progress.finished == 1
    assert progress.progress_percent == 50.0


def test_progress_for_draft_is_empty(db_session, created_experiment):

    progress = ExperimentService(db_session).get_progress(
        created_experiment.id
    )

    assert progress.total_jobs == 0
    assert progress.progress_percent == 0.0


# API

def test_submit_api(client, created_experiment):

    response = client.post(
        f"{BASE_URL}/experiments/{created_experiment.id}/submit"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "queued"

    repeat = client.post(
        f"{BASE_URL}/experiments/{created_experiment.id}/submit"
    )

    assert repeat.status_code == 409
    assert repeat.json()["error"]["code"] == "RESOURCE_CONFLICT"


def test_submit_api_missing_experiment(client):

    response = client.post(f"{BASE_URL}/experiments/{uuid4()}/submit")

    assert response.status_code == 404


def test_progress_api(client, queued_experiment):

    response = client.get(
        f"{BASE_URL}/experiments/{queued_experiment.id}/progress"
    )

    body = response.json()

    assert response.status_code == 200
    assert body["experiment_status"] == "queued"
    assert body["total_jobs"] == 2
    assert body["queued"] == 2


def test_jobs_api_lists_without_lease_token(
    client,
    queue_service,
    queued_experiment,
):

    queue_service.claim_jobs("worker-1")

    response = client.get(
        f"{BASE_URL}/experiments/{queued_experiment.id}/jobs"
    )

    body = response.json()

    assert response.status_code == 200
    assert body["total"] == 2
    assert len(body["items"]) == 2
    assert all("lease_token" not in item for item in body["items"])

    running = client.get(
        f"{BASE_URL}/experiments/{queued_experiment.id}/jobs",
        params={"status": "running"},
    ).json()

    assert running["total"] == 1
    assert running["items"][0]["worker_id"] == "worker-1"


def test_jobs_api_pagination(client, queued_experiment):

    first = client.get(
        f"{BASE_URL}/experiments/{queued_experiment.id}/jobs",
        params={"limit": 1, "offset": 0},
    ).json()

    second = client.get(
        f"{BASE_URL}/experiments/{queued_experiment.id}/jobs",
        params={"limit": 1, "offset": 1},
    ).json()

    assert first["total"] == 2
    assert first["items"][0]["id"] != second["items"][0]["id"]


@pytest.mark.parametrize(
    "params",
    [
        {"status": "unknown"},
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
    ],
)
def test_jobs_api_invalid_query(client, queued_experiment, params):

    response = client.get(
        f"{BASE_URL}/experiments/{queued_experiment.id}/jobs",
        params=params,
    )

    assert response.status_code == 422


def test_cancel_api_for_queued_experiment(client, queued_experiment):

    response = client.post(
        f"{BASE_URL}/experiments/{queued_experiment.id}/cancel"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"

    jobs = client.get(
        f"{BASE_URL}/experiments/{queued_experiment.id}/jobs",
        params={"status": "cancelled"},
    ).json()

    assert jobs["total"] == 2
