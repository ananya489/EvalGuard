"""Baselines, regression comparison and quality gates (Module 12).

The ``pair`` fixture builds two completed runs of the same 2-case, 1-model
experiment (correctness = exact_match, the primary metric):

    case 1 ("Networking"):    baseline em 1.0 f1 1.0  |  candidate em 1.0 f1 1.0
    case 2 (no category):     baseline em 1.0 f1 0.8  |  candidate em 0.0 f1 0.4

so correctness drops 100% -> 50% (-50 pp), token_f1 0.9 -> 0.7 (-20 pp),
pass rate 1.0 -> 0.5, and case 2 is newly failed.
"""

from uuid import uuid4

import pytest

from sqlalchemy import select

from app.evaluation.scorer import ScoreOutcome
from app.llm.types import LLMResponse
from app.models.activity_event import ActivityEvent
from app.models.dataset_version import DatasetVersion
from app.models.evaluation_job import EvaluationJob
from app.models.test_case import TestCase as DatasetCase
from app.schemas.experiment import ExperimentCreate
from app.services.experiment_service import ExperimentService
from app.services.quality_service import severity


BASE_URL = "/api/v1"


def run(db_session, queue_service, experiment_id, scores_by_position):
    """Submit, then complete each job with the planned (em, f1) scores."""

    ExperimentService(db_session).submit_experiment(experiment_id)

    positions = dict(
        db_session.execute(
            select(EvaluationJob.id, DatasetCase.position)
            .join(DatasetCase, DatasetCase.id == EvaluationJob.test_case_id)
            .where(EvaluationJob.experiment_id == experiment_id)
        ).all()
    )

    for handle in queue_service.claim_jobs("worker", limit=10):
        em, f1 = scores_by_position[positions[handle.id]]
        queue_service.complete_job(
            handle.id,
            handle.lease_token,
            result=LLMResponse(provider="ollama", model_identifier="m", text="a", latency_ms=100),
            scores=[
                ScoreOutcome(metric="exact_match", score=em),
                ScoreOutcome(metric="token_f1", score=f1),
            ],
        )


@pytest.fixture
def pair(db_session, queue_service, experiment_resources, created_experiment):

    case_one = db_session.scalars(
        select(DatasetCase).where(
            DatasetCase.dataset_version_id == experiment_resources["version"].id,
            DatasetCase.position == 1,
        )
    ).one()
    case_one.category = "Networking"
    db_session.flush()

    run(db_session, queue_service, created_experiment.id, {1: (1.0, 1.0), 2: (1.0, 0.8)})

    candidate = ExperimentService(db_session).rerun_experiment(created_experiment.id)
    run(db_session, queue_service, candidate.id, {1: (1.0, 1.0), 2: (0.0, 0.4)})

    return created_experiment, candidate


def add_gate(client, project_id, metric, threshold, name=None):

    response = client.post(
        f"{BASE_URL}/projects/{project_id}/quality-gates",
        json={"name": name or f"{metric} rule", "metric": metric, "threshold": threshold},
    )
    assert response.status_code == 201, response.text
    return response.json()


# Severity

@pytest.mark.parametrize(
    "points,expected",
    [(None, "none"), (2.0, "none"), (-0.5, "none"), (-1.0, "minor"), (-3.0, "major"), (-5.0, "critical")],
)
def test_severity(points, expected):

    assert severity(points) == expected


# Baselines

def test_baseline_lifecycle(client, db_session, pair):

    baseline, _ = pair
    project = baseline.project_id

    assert client.get(f"{BASE_URL}/projects/{project}/baseline").status_code == 404

    body = client.put(
        f"{BASE_URL}/projects/{project}/baseline", json={"experiment_id": str(baseline.id)}
    ).json()

    assert body["experiment_id"] == str(baseline.id)
    assert client.get(f"{BASE_URL}/projects/{project}/baseline").json()["experiment_id"] == str(baseline.id)
    assert [b["project_id"] for b in client.get(f"{BASE_URL}/baselines").json()] == [str(project)]

    assert client.delete(f"{BASE_URL}/projects/{project}/baseline").status_code == 204
    assert client.get(f"{BASE_URL}/projects/{project}/baseline").status_code == 404

    events = db_session.scalars(
        select(ActivityEvent.action).where(
            ActivityEvent.project_id == project,
            ActivityEvent.action.like("baseline%"),
        )
    ).all()
    assert sorted(events) == ["baseline_cleared", "baseline_set"]


def test_baseline_must_be_completed(client, created_experiment):

    response = client.put(
        f"{BASE_URL}/projects/{created_experiment.project_id}/baseline",
        json={"experiment_id": str(created_experiment.id)},
    )

    assert response.status_code == 409


def test_baseline_must_belong_to_project(client, pair):

    other = client.post(f"{BASE_URL}/projects", json={"name": "Other project"}).json()

    response = client.put(
        f"{BASE_URL}/projects/{other['id']}/baseline", json={"experiment_id": str(pair[0].id)}
    )

    assert response.status_code == 409


@pytest.mark.parametrize("missing", ["project", "experiment"])
def test_baseline_missing_resources(client, pair, missing):

    project = uuid4() if missing == "project" else pair[0].project_id
    experiment = uuid4() if missing == "experiment" else pair[0].id

    response = client.put(
        f"{BASE_URL}/projects/{project}/baseline", json={"experiment_id": str(experiment)}
    )

    assert response.status_code == 404


# Gate CRUD

def test_gate_crud(client, db_session, created_experiment):

    project = created_experiment.project_id
    gate = add_gate(client, project, "correctness_min", 0.8, name="Correctness floor")

    assert gate["enabled"] is True

    updated = client.patch(
        f"{BASE_URL}/quality-gates/{gate['id']}", json={"threshold": 0.7, "enabled": False}
    ).json()
    assert (updated["threshold"], updated["enabled"]) == (0.7, False)

    listed = client.get(f"{BASE_URL}/quality-gates", params={"project_id": str(project)}).json()
    assert [g["id"] for g in listed["items"]] == [gate["id"]]

    assert client.delete(f"{BASE_URL}/quality-gates/{gate['id']}").status_code == 204
    assert client.get(f"{BASE_URL}/quality-gates", params={"project_id": str(project)}).json()["items"] == []

    actions = db_session.scalars(
        select(ActivityEvent.action).where(ActivityEvent.resource_id == gate["id"])
    ).all()
    assert sorted(actions) == ["quality_gate_created", "quality_gate_deleted", "quality_gate_updated"]


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "Bad", "metric": "correctness_min", "threshold": 1.5},
        {"name": "Bad", "metric": "error_rate_max", "threshold": 2},
        {"name": "Bad", "metric": "latency_max_ms", "threshold": -1},
        {"name": "Bad", "metric": "bleu_min", "threshold": 0.5},
        {"name": "x", "metric": "cost_max_usd", "threshold": 1},
    ],
)
def test_gate_validation(client, created_experiment, payload):

    response = client.post(
        f"{BASE_URL}/projects/{created_experiment.project_id}/quality-gates", json=payload
    )

    assert response.status_code == 422


def test_gate_update_rechecks_ratio_threshold(client, created_experiment):

    gate = add_gate(client, created_experiment.project_id, "pass_rate_min", 0.5)

    response = client.patch(f"{BASE_URL}/quality-gates/{gate['id']}", json={"threshold": 3})

    assert response.status_code == 422
    assert "between 0 and 1" in response.json()["error"]["message"]


def test_gate_missing(client):

    assert client.patch(f"{BASE_URL}/quality-gates/{uuid4()}", json={"enabled": False}).status_code == 404
    assert client.delete(f"{BASE_URL}/quality-gates/{uuid4()}").status_code == 404
    assert client.post(
        f"{BASE_URL}/projects/{uuid4()}/quality-gates",
        json={"name": "Rule", "metric": "cost_max_usd", "threshold": 1},
    ).status_code == 404


# Gate checks

def test_gate_check_without_baseline(client, pair):

    _, candidate = pair
    project = candidate.project_id

    add_gate(client, project, "correctness_drop_max", 5)
    add_gate(client, project, "latency_max_ms", 1000)
    add_gate(client, project, "error_rate_max", 0.1)
    add_gate(client, project, "cost_max_usd", 1)

    body = client.post(f"{BASE_URL}/experiments/{candidate.id}/gate-check").json()

    assert body["passed"] is True
    assert body["baseline_experiment_id"] is None
    assert {r["metric"]: r["status"] for r in body["results"]} == {
        "correctness_drop_max": "skipped", "latency_max_ms": "passed",
        "error_rate_max": "passed", "cost_max_usd": "skipped",
    }
    assert body["stats"]["latency_p95_ms"] == 100.0
    assert body["stats"]["error_rate"] == 0.0


def test_gate_check_failures_against_baseline(client, db_session, pair):

    baseline, candidate = pair
    project = candidate.project_id

    client.put(f"{BASE_URL}/projects/{project}/baseline", json={"experiment_id": str(baseline.id)})
    add_gate(client, project, "correctness_min", 0.8)
    add_gate(client, project, "pass_rate_min", 0.9)
    add_gate(client, project, "correctness_drop_max", 5)

    body = client.post(f"{BASE_URL}/experiments/{candidate.id}/gate-check").json()

    assert body["passed"] is False
    assert body["baseline_experiment_id"] == str(baseline.id)
    results = {r["metric"]: r for r in body["results"]}
    assert {m: (r["status"], r["actual"]) for m, r in results.items()} == {
        "correctness_min": ("failed", 0.5),
        "pass_rate_min": ("failed", 0.5),
        "correctness_drop_max": ("failed", 50.0),
    }
    assert results["correctness_min"]["reason"] == "0.5 < 0.8"

    # The baseline itself passes its own gates (drop gate skipped).
    own = client.post(f"{BASE_URL}/experiments/{baseline.id}/gate-check").json()
    assert own["passed"] is True
    assert {r["metric"]: r["status"] for r in own["results"]} == {
        "correctness_min": "passed", "pass_rate_min": "passed", "correctness_drop_max": "skipped",
    }

    event = db_session.scalars(
        select(ActivityEvent).where(
            ActivityEvent.experiment_id == candidate.id,
            ActivityEvent.action == "gate_check_failed",
        )
    ).one()
    assert event.severity == "error"


def test_gate_check_strict_mode(client, pair):

    baseline, candidate = pair
    add_gate(client, candidate.project_id, "correctness_min", 0.8)

    failing = client.post(f"{BASE_URL}/experiments/{candidate.id}/gate-check", params={"strict": "true"})
    passing = client.post(f"{BASE_URL}/experiments/{baseline.id}/gate-check", params={"strict": "true"})

    assert failing.status_code == 412
    assert failing.json()["passed"] is False
    assert passing.status_code == 200


def test_disabled_gates_are_ignored(client, pair):

    _, candidate = pair
    gate = add_gate(client, candidate.project_id, "correctness_min", 0.8)
    client.patch(f"{BASE_URL}/quality-gates/{gate['id']}", json={"enabled": False})

    body = client.post(f"{BASE_URL}/experiments/{candidate.id}/gate-check").json()

    assert body["passed"] is True
    assert body["results"] == []


def test_gate_check_requires_completed_experiment(client, created_experiment):

    response = client.post(f"{BASE_URL}/experiments/{created_experiment.id}/gate-check")

    assert response.status_code == 409


# Regression comparison

def test_compare(client, pair):

    baseline, candidate = pair
    add_gate(client, candidate.project_id, "correctness_drop_max", 5)

    body = client.get(
        f"{BASE_URL}/regressions/compare",
        params={"baseline_id": str(baseline.id), "candidate_id": str(candidate.id)},
    ).json()

    assert body["compatible"] is True
    assert body["issues"] == []

    deltas = {d["metric"]: d for d in body["deltas"]}

    assert list(deltas) == ["correctness", "pass_rate", "exact_match", "token_f1"]
    assert deltas["correctness"] == {
        "metric": "correctness", "baseline": 1.0, "candidate": 0.5,
        "delta_points": -50.0, "delta_relative_pct": -50.0, "severity": "critical",
    }
    assert deltas["token_f1"]["delta_points"] == pytest.approx(-20.0)
    assert deltas["pass_rate"]["candidate"] == 0.5

    assert [c["position"] for c in body["newly_failed"]] == [2]
    assert body["newly_failed"][0]["baseline_score"] == 1.0
    assert body["newly_failed"][0]["candidate_score"] == 0.0
    assert body["improved"] == []

    assert body["category_deltas"] == [
        {"category": "Networking", "baseline": 1.0, "candidate": 1.0, "delta_points": 0.0},
        {"category": "uncategorized", "baseline": 1.0, "candidate": 0.0, "delta_points": -100.0},
    ]

    # Gates are evaluated against the compared baseline.
    assert body["gate_check"]["passed"] is False
    assert body["gate_check"]["results"][0]["actual"] == 50.0


def test_compare_reports_improvements(client, pair):

    baseline, candidate = pair

    body = client.get(
        f"{BASE_URL}/regressions/compare",
        params={"baseline_id": str(candidate.id), "candidate_id": str(baseline.id)},
    ).json()

    assert [c["position"] for c in body["improved"]] == [2]
    assert body["newly_failed"] == []
    assert {d["metric"]: d["severity"] for d in body["deltas"]}["correctness"] == "none"


def test_compare_different_dataset_versions(
    client, db_session, queue_service, experiment_resources, experiment_payload, pair,
):

    baseline, _ = pair

    version = DatasetVersion(
        dataset_id=experiment_resources["dataset"].id, version_number=2,
        source_format="json", checksum="d" * 64, test_case_count=1,
    )
    db_session.add(version)
    db_session.flush()
    db_session.add(DatasetCase(dataset_version_id=version.id, input="Q", expected_output="A", position=1))
    db_session.flush()

    other = ExperimentService(db_session).create_experiment(
        project_id=experiment_resources["project"].id,
        data=ExperimentCreate(**{**experiment_payload, "dataset_version_id": str(version.id)}),
    )
    run(db_session, queue_service, other.id, {1: (1.0, 1.0)})

    body = client.get(
        f"{BASE_URL}/regressions/compare",
        params={"baseline_id": str(baseline.id), "candidate_id": str(other.id)},
    ).json()

    assert body["compatible"] is False
    assert "different dataset versions" in body["issues"][0]
    assert body["newly_failed"] == []
    assert body["category_deltas"] == []
    assert {d["metric"] for d in body["deltas"]} >= {"correctness", "pass_rate"}


def test_compare_rejections(client, pair, created_experiment):

    baseline, candidate = pair
    url = f"{BASE_URL}/regressions/compare"

    same = client.get(url, params={"baseline_id": str(baseline.id), "candidate_id": str(baseline.id)})
    missing = client.get(url, params={"baseline_id": str(uuid4()), "candidate_id": str(candidate.id)})

    assert same.status_code == 409
    assert missing.status_code == 404
    assert client.get(url, params={"baseline_id": str(baseline.id)}).status_code == 422


def test_compare_requires_completed_runs(client, db_session, pair):

    baseline, _ = pair
    draft = ExperimentService(db_session).rerun_experiment(baseline.id)

    response = client.get(
        f"{BASE_URL}/regressions/compare",
        params={"baseline_id": str(baseline.id), "candidate_id": str(draft.id)},
    )

    assert response.status_code == 409


def test_gate_check_preview_does_not_record(client, db_session, pair):

    _, candidate = pair
    add_gate(client, candidate.project_id, "correctness_min", 0.8)

    client.post(f"{BASE_URL}/experiments/{candidate.id}/gate-check", params={"record": "false"})

    assert db_session.scalars(
        select(ActivityEvent).where(
            ActivityEvent.experiment_id == candidate.id,
            ActivityEvent.action.like("gate_check%"),
        )
    ).all() == []
