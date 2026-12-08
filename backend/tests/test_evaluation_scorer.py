"""Scorer orchestration, embedding adapters, judge selection and score storage."""

import uuid

from unittest.mock import MagicMock

import httpx
import pytest

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.constants.experiment import EvaluationMetric
from app.evaluation.scorer import (
    JUDGE_NOT_CONFIGURED,
    JUDGE_PARSE_ERROR,
    SCORER_ERROR,
    EvaluationScorer,
    ScoreOutcome,
    ScoringInput,
)
from app.llm.base import BaseLLMAdapter
from app.llm.embeddings import (
    BaseEmbeddingAdapter,
    OllamaEmbeddingAdapter,
    create_embedding_adapter,
)
from app.llm.exceptions import (
    LLMConfigurationError,
    LLMConnectionError,
    LLMInvalidResponseError,
    LLMModelNotFoundError,
    LLMTimeoutError,
)
from app.llm.types import LLMResponse
from app.models.evaluation_job import EvaluationJob
from app.models.evaluation_score import EvaluationScore
from app.models.llm_model import LLMModel
from app.repositories.evaluation_score_repository import (
    EvaluationScoreRepository,
)
from app.worker.context import load_job_context


BASE_URL = "/api/v1"

ALL_METRICS = [metric.value for metric in EvaluationMetric]


class FakeEmbedder(BaseEmbeddingAdapter):

    def __init__(self, vectors=None, error=None):
        super().__init__("fake-embed")
        self.vectors = vectors or [[1.0, 0.0], [1.0, 0.0]]
        self.error = error
        self.calls = []

    def embed(self, texts, timeout_seconds):
        self.calls.append((texts, timeout_seconds))
        if self.error:
            raise self.error
        return self.vectors


class FakeJudge(BaseLLMAdapter):

    def __init__(self, reply='{"score": 4, "reason": "Mostly right"}'):
        super().__init__("fake-judge")
        self.reply = reply
        self.requests = []

    @property
    def provider(self):
        return "ollama"

    def generate(self, request):
        self.requests.append(request)
        return LLMResponse(
            provider="ollama",
            model_identifier="fake-judge",
            text=self.reply,
            latency_ms=3.0,
        )


def make_scorer(embedder=None, judge=None):

    embedder = embedder or FakeEmbedder()
    judge = judge or FakeJudge()

    scorer = EvaluationScorer(
        embedding_factory=lambda: embedder,
        judge_factory=lambda provider, model: judge,
    )

    return scorer, embedder, judge


def scoring_input(**overrides):

    values = dict(
        metrics=ALL_METRICS,
        question="What is TCP?",
        context=None,
        expected_output="Transmission Control Protocol",
        response_text="Transmission Control Protocol",
        judge_provider="ollama",
        judge_model_identifier="judge-model",
        judge_timeout_seconds=45,
    )
    values.update(overrides)

    return ScoringInput(**values)


def by_metric(outcomes):

    return {outcome.metric.value: outcome for outcome in outcomes}


# Scorer

def test_scorer_computes_all_metrics():

    scorer, embedder, judge = make_scorer()

    outcomes = by_metric(scorer.score(scoring_input()))

    assert outcomes["exact_match"].score == 1.0
    assert outcomes["token_f1"].score == 1.0
    assert outcomes["semantic_similarity"].score == pytest.approx(1.0)
    assert outcomes["llm_judge"].score == 0.75
    assert outcomes["llm_judge"].details["rating"] == 4
    assert embedder.calls[0][0] == [
        "Transmission Control Protocol",
        "Transmission Control Protocol",
    ]

    request = judge.requests[0]

    assert request.temperature == 0
    assert request.timeout_seconds == 45
    assert "REFERENCE ANSWER" in request.prompt


def test_scorer_only_runs_selected_metrics():

    scorer, embedder, judge = make_scorer()

    outcomes = scorer.score(scoring_input(metrics=["exact_match"]))

    assert [outcome.metric.value for outcome in outcomes] == ["exact_match"]
    assert embedder.calls == []
    assert judge.requests == []


def test_failing_metric_is_isolated():

    scorer, _, _ = make_scorer(
        embedder=FakeEmbedder(error=LLMConnectionError("down")),
    )

    outcomes = by_metric(scorer.score(scoring_input()))

    assert outcomes["semantic_similarity"].score is None
    assert outcomes["semantic_similarity"].error_code == "LLMConnectionError"
    assert outcomes["exact_match"].score == 1.0
    assert outcomes["llm_judge"].score == 0.75


def test_unparseable_judge_reply_is_recorded():

    scorer, _, _ = make_scorer(judge=FakeJudge(reply="I think it's good"))

    outcome = by_metric(scorer.score(scoring_input()))["llm_judge"]

    assert outcome.error_code == JUDGE_PARSE_ERROR


def test_judge_without_snapshot_is_not_configured():

    scorer, _, judge = make_scorer()

    outcome = by_metric(
        scorer.score(scoring_input(judge_provider=None, judge_model_identifier=None))
    )["llm_judge"]

    assert outcome.error_code == JUDGE_NOT_CONFIGURED
    assert judge.requests == []


def test_unexpected_scorer_error_is_recorded():

    scorer, _, _ = make_scorer(
        embedder=FakeEmbedder(vectors=[[0.0, 0.0], [1.0, 0.0]]),
    )

    outcome = by_metric(scorer.score(scoring_input()))["semantic_similarity"]

    assert outcome.error_code == SCORER_ERROR


def test_empty_response_scores_zero_without_provider_calls():

    scorer, embedder, judge = make_scorer()

    outcomes = by_metric(scorer.score(scoring_input(response_text="  ")))

    assert outcomes["semantic_similarity"].score == 0.0
    assert outcomes["llm_judge"].score == 0.0
    assert outcomes["exact_match"].score == 0.0
    assert embedder.calls == []
    assert judge.requests == []


@pytest.mark.parametrize(
    "values",
    [
        {"metric": "exact_match"},
        {"metric": "exact_match", "score": 1.0, "error_code": "x"},
        {"metric": "exact_match", "score": 1.5},
    ],
)
def test_score_outcome_requires_exactly_one_result(values):

    with pytest.raises(ValueError):
        ScoreOutcome(**values)


# Embedding adapters

def _mock_client(monkeypatch, response=None, error=None):

    client = MagicMock()
    client.__enter__.return_value = client

    if error is not None:
        client.post.side_effect = error
    else:
        client.post.return_value = response

    monkeypatch.setattr(
        "app.llm.embeddings.httpx.Client",
        lambda **kwargs: client,
    )

    return client


def _response(status, body=None):

    return httpx.Response(
        status_code=status,
        json=body,
        request=httpx.Request("POST", "http://127.0.0.1:11434/api/embed"),
    )


def test_ollama_embeddings(monkeypatch):

    client = _mock_client(
        monkeypatch,
        _response(200, {"embeddings": [[0.1, 0.2], [0.3, 0.4]]}),
    )

    adapter = OllamaEmbeddingAdapter("nomic-embed-text", "http://127.0.0.1:11434")

    vectors = adapter.embed(["a", "b"], timeout_seconds=5)

    assert vectors == [[0.1, 0.2], [0.3, 0.4]]
    assert client.post.call_args.kwargs["json"] == {
        "model": "nomic-embed-text",
        "input": ["a", "b"],
    }


@pytest.mark.parametrize(
    "kwargs,error",
    [
        ({"error": httpx.ReadTimeout("slow")}, LLMTimeoutError),
        ({"error": httpx.ConnectError("refused")}, LLMConnectionError),
        ({"response": _response(404, {"error": "missing"})}, LLMModelNotFoundError),
        ({"response": _response(200, {"embeddings": [[0.1]]})}, LLMInvalidResponseError),
        ({"response": _response(200, {"embeddings": [["x"], [1]]})}, LLMInvalidResponseError),
    ],
)
def test_ollama_embedding_errors(monkeypatch, kwargs, error):

    _mock_client(monkeypatch, **kwargs)

    adapter = OllamaEmbeddingAdapter("nomic-embed-text", "http://127.0.0.1:11434")

    with pytest.raises(error):
        adapter.embed(["a", "b"], timeout_seconds=5)


def test_embedding_factory_rejects_unknown_provider():

    with pytest.raises(LLMConfigurationError):
        create_embedding_adapter(provider="unknown", model_identifier="m")


def test_embedding_factory_builds_ollama_adapter():

    adapter = create_embedding_adapter(provider="ollama", model_identifier="m")

    assert isinstance(adapter, OllamaEmbeddingAdapter)


# Judge selection on experiments

def _judge_payload(experiment_payload, judge_id=None, metrics=None):

    payload = {
        **experiment_payload,
        "metrics": metrics or ["exact_match", "llm_judge"],
    }

    if judge_id is not None:
        payload["judge_model_id"] = str(judge_id)

    return payload


def test_create_experiment_with_judge(
    client,
    experiment_resources,
    experiment_payload,
    second_model,
):

    response = client.post(
        f"{BASE_URL}/projects/{experiment_resources['project'].id}/experiments",
        json=_judge_payload(experiment_payload, second_model.id),
    )

    body = response.json()

    assert response.status_code == 201
    assert body["judge_llm_model_id"] == str(second_model.id)
    assert body["judge_provider"] == "groq"
    assert body["judge_model_identifier"] == second_model.model_identifier
    assert body["judge_timeout_seconds"] == 30


def test_experiment_without_judge_has_null_judge_fields(client, created_experiment):

    body = client.get(f"{BASE_URL}/experiments/{created_experiment.id}").json()

    assert body["judge_llm_model_id"] is None
    assert body["judge_provider"] is None


@pytest.mark.parametrize(
    "with_judge,metrics",
    [
        (False, ["llm_judge"]),
        (True, ["exact_match"]),
    ],
)
def test_judge_and_metric_must_match(
    client,
    experiment_resources,
    experiment_payload,
    second_model,
    with_judge,
    metrics,
):

    response = client.post(
        f"{BASE_URL}/projects/{experiment_resources['project'].id}/experiments",
        json=_judge_payload(
            experiment_payload,
            second_model.id if with_judge else None,
            metrics,
        ),
    )

    assert response.status_code == 422


def test_missing_judge_model(client, experiment_resources, experiment_payload):

    response = client.post(
        f"{BASE_URL}/projects/{experiment_resources['project'].id}/experiments",
        json=_judge_payload(experiment_payload, uuid.uuid4()),
    )

    assert response.status_code == 404


def test_inactive_judge_model(
    client,
    db_session,
    experiment_resources,
    experiment_payload,
    second_model,
):

    second_model.is_active = False
    db_session.flush()

    response = client.post(
        f"{BASE_URL}/projects/{experiment_resources['project'].id}/experiments",
        json=_judge_payload(experiment_payload, second_model.id),
    )

    assert response.status_code == 409


def test_job_context_includes_scoring_fields(
    db_session,
    client,
    experiment_resources,
    experiment_payload,
    second_model,
):

    created = client.post(
        f"{BASE_URL}/projects/{experiment_resources['project'].id}/experiments",
        json=_judge_payload(experiment_payload, second_model.id),
    ).json()

    client.post(f"{BASE_URL}/experiments/{created['id']}/submit")

    job_id = client.get(
        f"{BASE_URL}/experiments/{created['id']}/jobs"
    ).json()["items"][0]["id"]

    context = load_job_context(db_session, uuid.UUID(job_id))

    assert context.metrics == ["exact_match", "llm_judge"]
    assert context.expected_output in {
        "Transmission Control Protocol",
        "Domain Name System",
    }
    assert context.judge_provider == "groq"
    assert context.to_scoring_input("x").judge_timeout_seconds == 30


# Score storage

def test_scores_stored_with_completion_and_idempotent(
    db_session,
    queue_service,
    queued_experiment,
):

    handle = queue_service.claim_jobs("worker-1")[0]
    job = db_session.get(EvaluationJob, handle.id)

    repository = EvaluationScoreRepository(db_session)
    repository.upsert_for_job(
        job,
        [ScoreOutcome(metric="exact_match", error_code="LLMTimeoutError")],
    )
    db_session.flush()

    queue_service.complete_job(
        handle.id,
        handle.lease_token,
        scores=[
            ScoreOutcome(metric="exact_match", score=1.0),
            ScoreOutcome(
                metric="token_f1",
                score=0.5,
                details={"precision": 0.5, "recall": 0.5},
            ),
        ],
    )

    rows = repository.list_by_job(handle.id)

    for row in rows:
        db_session.refresh(row)

    assert [(row.metric, row.score, row.error_code) for row in rows] == [
        ("exact_match", 1.0, None),
        ("token_f1", 0.5, None),
    ]
    assert rows[1].details == {"precision": 0.5, "recall": 0.5}
    assert rows[0].scorer_version == "1"


@pytest.mark.parametrize(
    "values",
    [
        {"score": None, "error_code": None},
        {"score": 0.5, "error_code": "x"},
        {"score": 1.5, "error_code": None},
        {"score": 0.5, "error_code": None, "metric": "bleu"},
    ],
)
def test_score_constraints(db_session, queued_experiment, values):

    job = db_session.scalars(
        select(EvaluationJob).where(
            EvaluationJob.experiment_id == queued_experiment.id
        )
    ).first()

    row = EvaluationScore(
        job_id=job.id,
        experiment_id=job.experiment_id,
        experiment_model_id=job.experiment_model_id,
        test_case_id=job.test_case_id,
        metric=values.pop("metric", "exact_match"),
        scorer_version="1",
        **values,
    )

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(row)
            db_session.flush()


def test_judge_snapshot_constraint(db_session, created_experiment):

    from app.models.experiment import Experiment

    experiment = db_session.get(Experiment, created_experiment.id)

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            experiment.judge_provider = "ollama"
            db_session.flush()
