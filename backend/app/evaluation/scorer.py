"""Compute every selected metric for one model response.

Each metric is isolated: a failing metric records an error code without
affecting the stored response or the other metrics.
"""

import logging

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.constants.experiment import EvaluationMetric
from app.core.config import Settings, settings as default_settings
from app.evaluation.judge import (
    JUDGE_SYSTEM_PROMPT,
    JudgeParseError,
    build_judge_prompt,
    judge_score,
    parse_judge_reply,
)
from app.evaluation.metrics import (
    cosine_similarity,
    exact_match,
    similarity_score,
    token_f1,
)
from app.llm.base import BaseLLMAdapter
from app.llm.embeddings import BaseEmbeddingAdapter, create_embedding_adapter
from app.llm.exceptions import LLMError
from app.llm.factory import LLMAdapterFactory
from app.llm.types import LLMRequest


logger = logging.getLogger(__name__)


SCORER_VERSION = "1"

JUDGE_NOT_CONFIGURED = "judge_not_configured"
JUDGE_PARSE_ERROR = "judge_parse_error"
SCORER_ERROR = "scorer_error"

EmbeddingFactory = Callable[[], BaseEmbeddingAdapter]
JudgeFactory = Callable[[str, str], BaseLLMAdapter]


class ScoreOutcome(BaseModel):

    model_config = ConfigDict(frozen=True)

    metric: EvaluationMetric
    score: float | None = Field(default=None, ge=0, le=1)
    details: dict[str, Any] | None = None
    error_code: str | None = Field(default=None, max_length=50)

    @model_validator(mode="after")
    def exactly_one_outcome(self) -> "ScoreOutcome":

        if (self.score is None) == (self.error_code is None):
            raise ValueError("Set exactly one of score or error_code")

        return self


class ScoringInput(BaseModel):
    """Everything a scorer needs, independent of the database."""

    model_config = ConfigDict(frozen=True)

    metrics: list[EvaluationMetric]
    question: str
    context: str | None
    expected_output: str
    response_text: str
    judge_provider: str | None = None
    judge_model_identifier: str | None = None
    judge_timeout_seconds: int | None = None


def default_judge_factory(provider: str, model_identifier: str) -> BaseLLMAdapter:

    return LLMAdapterFactory.create(
        provider=provider,
        model_identifier=model_identifier,
    )


class EvaluationScorer:

    def __init__(
        self,
        embedding_factory: EmbeddingFactory = create_embedding_adapter,
        judge_factory: JudgeFactory = default_judge_factory,
        settings: Settings = default_settings,
    ) -> None:

        self._embedding_factory = embedding_factory
        self._judge_factory = judge_factory
        self._settings = settings

    def score(self, data: ScoringInput) -> list[ScoreOutcome]:

        handlers = {
            EvaluationMetric.EXACT_MATCH: self._exact_match,
            EvaluationMetric.TOKEN_F1: self._token_f1,
            EvaluationMetric.SEMANTIC_SIMILARITY: self._semantic_similarity,
            EvaluationMetric.LLM_JUDGE: self._llm_judge,
        }

        outcomes = []

        for metric in data.metrics:

            metric = EvaluationMetric(metric)

            try:
                outcomes.append(handlers[metric](data))

            except LLMError as exc:
                outcomes.append(
                    ScoreOutcome(metric=metric, error_code=type(exc).__name__)
                )

            except JudgeParseError:
                outcomes.append(
                    ScoreOutcome(metric=metric, error_code=JUDGE_PARSE_ERROR)
                )

            except Exception:
                logger.exception("Scoring failed for metric %s", metric)
                outcomes.append(
                    ScoreOutcome(metric=metric, error_code=SCORER_ERROR)
                )

        return outcomes

    # Metrics

    @staticmethod
    def _exact_match(data: ScoringInput) -> ScoreOutcome:

        return ScoreOutcome(
            metric=EvaluationMetric.EXACT_MATCH,
            score=exact_match(data.response_text, data.expected_output),
        )

    @staticmethod
    def _token_f1(data: ScoringInput) -> ScoreOutcome:

        f1, precision, recall = token_f1(
            data.response_text,
            data.expected_output,
        )

        return ScoreOutcome(
            metric=EvaluationMetric.TOKEN_F1,
            score=f1,
            details={"precision": precision, "recall": recall},
        )

    def _semantic_similarity(self, data: ScoringInput) -> ScoreOutcome:

        if not data.response_text.strip():
            return ScoreOutcome(
                metric=EvaluationMetric.SEMANTIC_SIMILARITY,
                score=0.0,
                details={"reason": "empty_response"},
            )

        adapter = self._embedding_factory()

        response_vector, expected_vector = adapter.embed(
            [data.response_text, data.expected_output],
            timeout_seconds=self._settings.EMBEDDING_TIMEOUT_SECONDS,
        )

        cosine = cosine_similarity(response_vector, expected_vector)

        return ScoreOutcome(
            metric=EvaluationMetric.SEMANTIC_SIMILARITY,
            score=similarity_score(cosine),
            details={
                "cosine": cosine,
                "embedding_model": adapter.model_identifier,
            },
        )

    def _llm_judge(self, data: ScoringInput) -> ScoreOutcome:

        if not data.judge_provider or not data.judge_model_identifier:
            return ScoreOutcome(
                metric=EvaluationMetric.LLM_JUDGE,
                error_code=JUDGE_NOT_CONFIGURED,
            )

        if not data.response_text.strip():
            return ScoreOutcome(
                metric=EvaluationMetric.LLM_JUDGE,
                score=0.0,
                details={"reason": "empty_response"},
            )

        adapter = self._judge_factory(
            data.judge_provider,
            data.judge_model_identifier,
        )

        reply = adapter.generate(
            LLMRequest(
                prompt=build_judge_prompt(
                    question=data.question,
                    reference=data.expected_output,
                    candidate=data.response_text,
                    context=data.context,
                ),
                system_prompt=JUDGE_SYSTEM_PROMPT,
                temperature=0,
                max_tokens=self._settings.JUDGE_MAX_TOKENS,
                timeout_seconds=data.judge_timeout_seconds or 60,
            )
        )

        raw, reason = parse_judge_reply(reply.text)

        return ScoreOutcome(
            metric=EvaluationMetric.LLM_JUDGE,
            score=judge_score(raw),
            details={
                "rating": raw,
                "reason": reason,
                "judge_model": data.judge_model_identifier,
                "judge_latency_ms": reply.latency_ms,
                "judge_input_tokens": reply.usage.input_tokens,
                "judge_output_tokens": reply.usage.output_tokens,
            },
        )
