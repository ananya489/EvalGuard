"""Activity events, experiment lineage (rerun) and project history (Module 11)."""

from uuid import uuid4

import pytest

from sqlalchemy import func, select, update

from app.evaluation.scorer import ScoreOutcome
from app.llm.types import LLMResponse
from app.models.activity_event import ActivityEvent
from app.models.evaluation_job import EvaluationJob
from app.models.experiment_model import ExperimentModel
from app.models.llm_model import LLMModel
from app.services.experiment_service import ExperimentService


BASE_URL = "/api/v1"


def actions(db_session, **filters):

    statement = select(ActivityEvent.action).order_by(ActivityEvent.occurred_at)

    for field, value in filters.items():
        statement = statement.where(getattr(ActivityEvent, field) == value)

    return list(db_session.scalars(statement))


# Events written with each change

def test_project_lifecycle_events(client, db_session):

    project = client.post(f"{BASE_URL}/projects", json={"name": "Tracked"}).json()
    client.patch(f"{BASE_URL}/projects/{project['id']}", json={"description": "x"})
    client.delete(f"{BASE_URL}/projects/{project['id']}")

    assert actions(db_session, resource_id=project["id"]) == ["created", "updated", "deleted"]

    updated = db_session.scalars(
        select(ActivityEvent).where(
            ActivityEvent.action == "updated",
            ActivityEvent.resource_id == project["id"],
        )
    ).one()

    assert updated.details == {"fields": ["description"]}
    assert updated.event_type == "project"


def test_dataset_and_version_events(client, db_session):

    project = client.post(f"{BASE_URL}/projects", json={"name": "Data"}).json()
    dataset = client.post(
        f"{BASE_URL}/projects/{project['id']}/datasets",
        json={"name": "QA set"},
    ).json()

    client.post(
        f"{BASE_URL}/datasets/{dataset['id']}/versions",
        files={"file": ("qa.csv", b"input,expected_output\nQ,A\n", "text/csv")},
    )

    events = db_session.scalars(
        select(ActivityEvent)
        .where(ActivityEvent.project_id == project["id"])
        .order_by(ActivityEvent.occurred_at)
    ).all()

    assert [event.action for event in events] == ["created", "created", "version_uploaded"]
    assert events[2].resource_type == "dataset_version"
    assert events[2].details["test_case_count"] == 1


def test_failed_change_records_no_event(client, db_session, experiment_resources):

    project_id = experiment_resources["project"].id

    # The project still has a dataset, so deletion is rejected.
    response = client.delete(f"{BASE_URL}/projects/{project_id}")

    assert response.status_code == 409
    assert "deleted" not in actions(db_session, resource_id=project_id)


def test_model_events(client, db_session, experiment_resources):

    model_id = experiment_resources["model"].id

    client.post(f"{BASE_URL}/models/{model_id}/deactivate")
    client.post(f"{BASE_URL}/models/{model_id}/activate")

    assert actions(db_session, resource_id=model_id) == ["deactivated", "activated"]


def test_experiment_events(client, db_session, created_experiment):

    experiment_id = created_experiment.id

    client.patch(f"{BASE_URL}/experiments/{experiment_id}", json={"name": "Renamed"})
    client.post(f"{BASE_URL}/experiments/{experiment_id}/submit")
    client.post(f"{BASE_URL}/experiments/{experiment_id}/cancel")

    assert actions(db_session, experiment_id=experiment_id) == [
        "created", "updated", "submitted", "cancelled",
    ]

    cancelled = db_session.scalars(
        select(ActivityEvent).where(
            ActivityEvent.action == "cancelled",
            ActivityEvent.experiment_id == experiment_id,
        )
    ).one()

    assert cancelled.severity == "warning"
    assert cancelled.details == {"previous_status": "queued"}


def test_queue_events(db_session, queue_service, queued_experiment):

    first, second = queue_service.claim_jobs("worker-1", limit=2)

    queue_service.fail_job(
        first.id, first.lease_token,
        error_code="LLMAuthenticationError",
        error_message="Model provider request failed",
        retryable=False,
    )
    queue_service.complete_job(second.id, second.lease_token)

    events = db_session.scalars(
        select(ActivityEvent)
        .where(ActivityEvent.experiment_id == queued_experiment.id)
        .order_by(ActivityEvent.occurred_at)
    ).all()

    assert [event.action for event in events] == [
        "created", "submitted", "started", "failed", "completed",
    ]

    failed = events[3]
    assert (failed.event_type, failed.severity, failed.resource_id) == ("job", "error", first.id)
    assert failed.details["error_code"] == "LLMAuthenticationError"

    completed = events[4]
    assert completed.severity == "warning"
    assert completed.details == {"jobs": {"failed": 1, "succeeded": 1}}


def test_lease_recovery_event(db_session, queue_service, queued_experiment):

    handle = queue_service.claim_jobs("worker-1")[0]

    db_session.execute(
        update(EvaluationJob)
        .where(EvaluationJob.id == handle.id)
        .values(lease_expires_at=func.now() - func.make_interval(0, 0, 0, 0, 0, 0, 1))
    )
    db_session.flush()

    queue_service.recover_expired_leases()

    event = db_session.scalars(
        select(ActivityEvent).where(ActivityEvent.resource_id == handle.id)
    ).one()

    assert (event.event_type, event.action, event.severity) == (
        "worker", "lease_expired_requeued", "warning",
    )


# Rerun and lineage

def test_rerun_copies_configuration(client, db_session, created_experiment):

    snapshot = db_session.scalars(
        select(ExperimentModel).where(ExperimentModel.experiment_id == created_experiment.id)
    ).one()
    snapshot.temperature = 1.25
    db_session.flush()

    response = client.post(f"{BASE_URL}/experiments/{created_experiment.id}/rerun")
    body = response.json()

    assert response.status_code == 201
    assert body["parent_experiment_id"] == str(created_experiment.id)
    assert body["name"] == "Test Experiment (rerun)"
    assert body["status"] == "draft"
    assert body["metrics"] == ["exact_match", "token_f1"]
    assert body["dataset_version_id"] == str(created_experiment.dataset_version_id)
    assert body["models"][0]["temperature"] == 1.25
    assert body["id"] != str(created_experiment.id)

    event = db_session.scalars(
        select(ActivityEvent).where(
            ActivityEvent.action == "rerun_created",
            ActivityEvent.project_id == created_experiment.project_id,
        )
    ).one()
    assert event.details["parent_experiment_id"] == str(created_experiment.id)


def test_rerun_works_for_finished_experiments(client, queue_service, queued_experiment):

    for handle in queue_service.claim_jobs("worker-1", limit=2):
        queue_service.complete_job(handle.id, handle.lease_token)

    response = client.post(f"{BASE_URL}/experiments/{queued_experiment.id}/rerun")

    assert response.status_code == 201
    assert response.json()["status"] == "draft"


def test_rerun_truncates_long_names(db_session, created_experiment):

    service = ExperimentService(db_session)
    service.update_experiment(
        created_experiment.id,
        data=type(
            "U", (), {"model_dump": lambda self, **k: {"name": "x" * 150}}
        )(),
    )

    rerun = service.rerun_experiment(created_experiment.id)

    assert len(rerun.name) == 150
    assert rerun.name.endswith(" (rerun)")


def test_rerun_requires_active_models(client, db_session, created_experiment, experiment_resources):

    model = db_session.get(LLMModel, experiment_resources["model"].id)
    model.is_active = False
    db_session.flush()

    response = client.post(f"{BASE_URL}/experiments/{created_experiment.id}/rerun")

    assert response.status_code == 409


def test_rerun_missing_experiment(client):

    assert client.post(f"{BASE_URL}/experiments/{uuid4()}/rerun").status_code == 404


def test_parent_survives_as_null_when_draft_parent_deleted(db_session, created_experiment):

    service = ExperimentService(db_session)
    child = service.rerun_experiment(created_experiment.id)

    service.delete_experiment(created_experiment.id)

    assert service.get_experiment_detail(child.id).parent_experiment_id is None


# Activity API

def test_activity_api_filters_and_orders(client, created_experiment):

    client.post(f"{BASE_URL}/experiments/{created_experiment.id}/submit")
    client.post(f"{BASE_URL}/experiments/{created_experiment.id}/cancel")

    project = str(created_experiment.project_id)
    everything = client.get(
        f"{BASE_URL}/activity", params={"limit": 100, "project_id": project}
    ).json()
    times = [item["occurred_at"] for item in everything["items"]]

    assert times == sorted(times, reverse=True)

    warnings = client.get(
        f"{BASE_URL}/activity", params={"severity": "warning", "project_id": project}
    ).json()
    assert [item["action"] for item in warnings["items"]] == ["cancelled"]

    scoped = client.get(
        f"{BASE_URL}/experiments/{created_experiment.id}/activity"
    ).json()
    assert [item["action"] for item in scoped["items"]] == ["cancelled", "submitted", "created"]

    by_project = client.get(
        f"{BASE_URL}/activity",
        params={"project_id": str(created_experiment.project_id), "event_type": "experiment"},
    ).json()
    assert by_project["total"] == 3

    page = client.get(
        f"{BASE_URL}/activity", params={"limit": 1, "offset": 1, "project_id": project}
    ).json()
    assert len(page["items"]) == 1
    assert page["items"][0]["id"] == everything["items"][1]["id"]


@pytest.mark.parametrize(
    "params",
    [{"severity": "fatal"}, {"event_type": "nope"}, {"limit": 0}, {"limit": 101}, {"offset": -1}],
)
def test_activity_api_validation(client, params):

    assert client.get(f"{BASE_URL}/activity", params=params).status_code == 422


def test_experiment_activity_missing(client):

    assert client.get(f"{BASE_URL}/experiments/{uuid4()}/activity").status_code == 404


# History

def _complete(queue_service, f1_score):

    for handle in queue_service.claim_jobs("worker-1", limit=10):
        queue_service.complete_job(
            handle.id,
            handle.lease_token,
            result=LLMResponse(
                provider="ollama", model_identifier="m", text="a", latency_ms=100,
            ),
            scores=[
                ScoreOutcome(metric="exact_match", score=1.0),
                ScoreOutcome(metric="token_f1", score=f1_score),
            ],
        )


def test_project_history(client, db_session, queue_service, queued_experiment):

    _complete(queue_service, 0.5)

    rerun = ExperimentService(db_session).rerun_experiment(queued_experiment.id)
    ExperimentService(db_session).submit_experiment(rerun.id)
    _complete(queue_service, 0.9)

    # A draft experiment never appears in history.
    ExperimentService(db_session).rerun_experiment(queued_experiment.id)

    body = client.get(
        f"{BASE_URL}/projects/{queued_experiment.project_id}/history"
    ).json()

    assert [item["experiment_id"] for item in body["items"]] == [
        str(queued_experiment.id), str(rerun.id),
    ]

    first, second = body["items"]

    assert first["primary_metric"] == "exact_match"
    assert first["metric_means"] == {"exact_match": 1.0, "token_f1": 0.5}
    assert first["results"] == 2
    assert first["mean_latency_ms"] == 100.0
    assert first["total_cost_usd"] is None
    assert second["parent_experiment_id"] == str(queued_experiment.id)
    assert second["metric_means"]["token_f1"] == 0.9

    limited = client.get(
        f"{BASE_URL}/projects/{queued_experiment.project_id}/history",
        params={"limit": 1},
    ).json()
    assert [item["experiment_id"] for item in limited["items"]] == [str(rerun.id)]

    other_version = client.get(
        f"{BASE_URL}/projects/{queued_experiment.project_id}/history",
        params={"dataset_version_id": str(uuid4())},
    ).json()
    assert other_version["items"] == []


def test_history_missing_project(client):

    assert client.get(f"{BASE_URL}/projects/{uuid4()}/history").status_code == 404
