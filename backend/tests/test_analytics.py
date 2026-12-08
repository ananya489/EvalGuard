"""Results listing, summaries and CSV export (Module 9).

The ``scored_experiment`` fixture builds a 2-model x 2-case experiment
with hand-chosen latencies, tokens, costs and scores, so every expected
aggregate below can be checked by hand:

    Model A ("Test Model")         Model B ("Second Test Model")
    case 1: 100 ms, 10/20 tok,     case 1: 200 ms, 5/5 tok, cost unknown,
            $0.001, f1 1.0, em 1           f1 error, em 0, text "=SUM(A1)"
    case 2: 300 ms, 30/40 tok,     case 2: job failed (no result)
            $0.003, f1 0.5, em 0
"""

import csv
import io
import uuid

from decimal import Decimal

import pytest

from sqlalchemy import select

from app.evaluation.scorer import ScoreOutcome
from app.llm.types import LLMResponse, TokenUsage
from app.models.evaluation_job import EvaluationJob
from app.models.experiment_model import ExperimentModel
from app.models.test_case import TestCase as DatasetCase
from app.schemas.experiment import ExperimentCreate
from app.services.analytics_service import AnalyticsService, csv_safe
from app.services.experiment_service import ExperimentService


BASE_URL = "/api/v1"


def _response(latency, tokens_in, tokens_out, cost, text="answer"):

    return LLMResponse(
        provider="ollama",
        model_identifier="m",
        text=text,
        usage=TokenUsage(input_tokens=tokens_in, output_tokens=tokens_out),
        latency_ms=latency,
        cost_usd=cost,
    )


@pytest.fixture
def multi_model_experiment(
    db_session,
    experiment_resources,
    experiment_payload,
    second_model,
):

    service = ExperimentService(db_session)

    experiment = service.create_experiment(
        project_id=experiment_resources["project"].id,
        data=ExperimentCreate(
            **{
                **experiment_payload,
                "metrics": ["token_f1", "exact_match"],
                "models": [
                    {"llm_model_id": str(experiment_resources["model"].id)},
                    {"llm_model_id": str(second_model.id)},
                ],
            }
        ),
    )

    service.submit_experiment(experiment.id)

    return experiment


@pytest.fixture
def scored_experiment(db_session, queue_service, multi_model_experiment):

    handles = {
        handle.id: handle
        for handle in queue_service.claim_jobs("worker-1", limit=10)
    }

    rows = db_session.execute(
        select(
            EvaluationJob.id,
            ExperimentModel.model_name,
            DatasetCase.position,
        )
        .join(ExperimentModel, ExperimentModel.id == EvaluationJob.experiment_model_id)
        .join(DatasetCase, DatasetCase.id == EvaluationJob.test_case_id)
        .where(EvaluationJob.experiment_id == multi_model_experiment.id)
    ).all()

    plan = {
        ("Test Model", 1): (
            _response(100, 10, 20, Decimal("0.001")),
            [ScoreOutcome(metric="token_f1", score=1.0),
             ScoreOutcome(metric="exact_match", score=1.0)],
        ),
        ("Test Model", 2): (
            _response(300, 30, 40, Decimal("0.003")),
            [ScoreOutcome(metric="token_f1", score=0.5),
             ScoreOutcome(metric="exact_match", score=0.0)],
        ),
        ("Second Test Model", 1): (
            _response(200, 5, 5, None, text="=SUM(A1)"),
            [ScoreOutcome(metric="token_f1", error_code="LLMTimeoutError"),
             ScoreOutcome(metric="exact_match", score=0.0)],
        ),
    }

    for job_id, model_name, position in rows:

        handle = handles[job_id]
        planned = plan.get((model_name, position))

        if planned is None:
            queue_service.fail_job(
                job_id,
                handle.lease_token,
                error_code="LLMAuthenticationError",
                error_message="Model provider request failed",
                retryable=False,
            )
        else:
            response, scores = planned
            queue_service.complete_job(
                job_id,
                handle.lease_token,
                result=response,
                scores=scores,
            )

    return multi_model_experiment


def _model(summary, name):

    return next(model for model in summary["models"] if model["model_name"] == name)


def _metric(block, metric):

    return next(item for item in block["metrics"] if item["metric"] == metric)


# Summary

def test_summary_per_model(client, scored_experiment):

    body = client.get(
        f"{BASE_URL}/experiments/{scored_experiment.id}/summary"
    ).json()

    assert body["is_final"] is True
    assert body["experiment_status"] == "completed"
    assert body["primary_metric"] == "token_f1"

    model_a = _model(body, "Test Model")

    assert model_a["rank"] == 1
    assert model_a["jobs"] == {
        "total": 2, "queued": 0, "running": 0,
        "succeeded": 2, "failed": 0, "cancelled": 0,
    }
    assert model_a["results"] == 2
    assert model_a["latency"] == {"mean_ms": 200.0, "p50_ms": 200.0, "p95_ms": 290.0}
    assert model_a["tokens"] == {
        "input_total": 40, "output_total": 60,
        "input_mean": 20.0, "output_mean": 30.0,
    }
    assert Decimal(model_a["cost"]["total_usd"]) == Decimal("0.004")
    assert Decimal(model_a["cost"]["mean_usd"]) == Decimal("0.002")
    assert model_a["cost"]["known_cost_results"] == 2
    assert _metric(model_a, "token_f1") == {
        "metric": "token_f1", "mean": 0.75, "min": 0.5,
        "max": 1.0, "scored": 2, "errors": 0,
    }
    assert _metric(model_a, "exact_match")["mean"] == 0.5

    model_b = _model(body, "Second Test Model")

    assert model_b["rank"] is None
    assert model_b["jobs"]["succeeded"] == 1
    assert model_b["jobs"]["failed"] == 1
    assert model_b["results"] == 1
    assert model_b["cost"] == {
        "total_usd": None, "mean_usd": None, "known_cost_results": 0,
    }
    assert _metric(model_b, "token_f1") == {
        "metric": "token_f1", "mean": None, "min": None,
        "max": None, "scored": 0, "errors": 1,
    }
    assert _metric(model_b, "exact_match")["mean"] == 0.0

    # Ranked models come first.
    assert [model["model_name"] for model in body["models"]] == [
        "Test Model",
        "Second Test Model",
    ]


def test_summary_overall(client, scored_experiment):

    overall = client.get(
        f"{BASE_URL}/experiments/{scored_experiment.id}/summary"
    ).json()["overall"]

    assert overall["jobs"]["total"] == 4
    assert overall["jobs"]["succeeded"] == 3
    assert overall["jobs"]["failed"] == 1
    assert overall["results"] == 3
    # Percentiles are computed over all three latencies, not per model.
    assert overall["latency"] == {"mean_ms": 200.0, "p50_ms": 200.0, "p95_ms": 290.0}
    assert overall["tokens"]["input_total"] == 45
    assert overall["tokens"]["output_total"] == 65
    assert Decimal(overall["cost"]["total_usd"]) == Decimal("0.004")
    assert overall["cost"]["known_cost_results"] == 2
    assert _metric(overall, "token_f1")["errors"] == 1
    assert _metric(overall, "exact_match")["mean"] == pytest.approx(1 / 3)


def test_partial_summary_is_not_final(
    client,
    queue_service,
    multi_model_experiment,
):

    queue_service.claim_jobs("worker-1")

    body = client.get(
        f"{BASE_URL}/experiments/{multi_model_experiment.id}/summary"
    ).json()

    assert body["is_final"] is False
    assert body["experiment_status"] == "running"
    assert body["overall"]["jobs"]["running"] == 1
    assert body["overall"]["results"] == 0
    assert body["overall"]["latency"]["mean_ms"] is None
    assert all(model["rank"] is None for model in body["models"])


def test_draft_summary_is_empty(client, created_experiment):

    body = client.get(
        f"{BASE_URL}/experiments/{created_experiment.id}/summary"
    ).json()

    assert body["overall"]["jobs"]["total"] == 0
    assert body["is_final"] is False
    assert len(body["models"]) == 1
    assert body["models"][0]["results"] == 0


def test_tied_models_share_rank(db_session, queue_service, multi_model_experiment):

    for handle in queue_service.claim_jobs("worker-1", limit=10):
        queue_service.complete_job(
            handle.id,
            handle.lease_token,
            result=_response(10, 1, 1, None),
            scores=[
                ScoreOutcome(metric="token_f1", score=0.5),
                ScoreOutcome(metric="exact_match", score=0.0),
            ],
        )

    summary = AnalyticsService(db_session).summary(multi_model_experiment.id)

    assert [model.rank for model in summary.models] == [1, 1]


# Results

def test_results_list(client, scored_experiment):

    body = client.get(
        f"{BASE_URL}/experiments/{scored_experiment.id}/results",
        params={"limit": 100},
    ).json()

    assert body["total"] == 4

    first = body["items"][0]

    # Ordered by test case position, then model name.
    assert (first["test_case_position"], first["model_name"]) == (1, "Second Test Model")
    assert first["response_text"] == "=SUM(A1)"
    assert first["scores"]["token_f1"] == {
        "score": None, "error_code": "LLMTimeoutError", "details": None,
    }
    assert first["scores"]["exact_match"]["score"] == 0.0
    assert first["input"] == "What is TCP?"


def test_results_filters(client, scored_experiment, second_model):

    failed = client.get(
        f"{BASE_URL}/experiments/{scored_experiment.id}/results",
        params={"status": "failed"},
    ).json()

    assert failed["total"] == 1
    item = failed["items"][0]
    assert item["response_text"] is None
    assert item["latency_ms"] is None
    assert item["scores"] == {}
    assert item["last_error_code"] == "LLMAuthenticationError"

    snapshot_id = next(
        model["id"]
        for model in client.get(
            f"{BASE_URL}/experiments/{scored_experiment.id}"
        ).json()["models"]
        if model["llm_model_id"] == str(second_model.id)
    )

    by_model = client.get(
        f"{BASE_URL}/experiments/{scored_experiment.id}/results",
        params={"experiment_model_id": snapshot_id},
    ).json()

    assert by_model["total"] == 2
    assert {item["model_name"] for item in by_model["items"]} == {"Second Test Model"}


def test_results_pagination(client, scored_experiment):

    pages = [
        client.get(
            f"{BASE_URL}/experiments/{scored_experiment.id}/results",
            params={"limit": 3, "offset": offset},
        ).json()
        for offset in (0, 3)
    ]

    ids = [item["job_id"] for page in pages for item in page["items"]]

    assert len(pages[0]["items"]) == 3
    assert len(pages[1]["items"]) == 1
    assert len(set(ids)) == 4


@pytest.mark.parametrize(
    "path",
    ["results", "summary", "results/export"],
)
def test_missing_experiment(client, path):

    response = client.get(f"{BASE_URL}/experiments/{uuid.uuid4()}/{path}")

    assert response.status_code == 404


@pytest.mark.parametrize(
    "params",
    [{"limit": 0}, {"limit": 101}, {"offset": -1}, {"status": "nope"}],
)
def test_results_invalid_query(client, scored_experiment, params):

    response = client.get(
        f"{BASE_URL}/experiments/{scored_experiment.id}/results",
        params=params,
    )

    assert response.status_code == 422


# Export

def test_export_csv(client, scored_experiment):

    response = client.get(
        f"{BASE_URL}/experiments/{scored_experiment.id}/results/export"
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]

    rows = list(csv.DictReader(io.StringIO(response.text)))

    assert len(rows) == 4
    assert list(rows[0])[-4:] == [
        "score_token_f1",
        "error_token_f1",
        "score_exact_match",
        "error_exact_match",
    ]

    injected = rows[0]

    assert injected["response_text"] == "'=SUM(A1)"
    assert injected["error_token_f1"] == "LLMTimeoutError"
    assert injected["score_token_f1"] == ""

    failed = next(row for row in rows if row["job_status"] == "failed")

    assert failed["response_text"] == ""
    assert failed["last_error_code"] == "LLMAuthenticationError"


def test_export_csv_filtered(client, scored_experiment):

    response = client.get(
        f"{BASE_URL}/experiments/{scored_experiment.id}/results/export",
        params={"status": "failed"},
    )

    rows = list(csv.DictReader(io.StringIO(response.text)))

    assert len(rows) == 1


@pytest.mark.parametrize(
    "value,expected",
    [
        (None, ""),
        ("plain", "plain"),
        ("=1+1", "'=1+1"),
        ("+cmd", "'+cmd"),
        ("-2", "'-2"),
        ("@SUM", "'@SUM"),
        ("\tx", "'\tx"),
        (1.5, "1.5"),
    ],
)
def test_csv_safe(value, expected):

    assert csv_safe(value) == expected
