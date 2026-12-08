"""Baselines, regression comparison and quality gates (Module 12).

"Correctness" for an experiment is its llm_judge score when selected,
otherwise its primary (first) metric, matching the dashboard. A case
passes when its correctness score is at least PASS_THRESHOLD; failed
or unscored jobs never pass.
"""

import uuid

from collections import defaultdict
from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy import and_, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.constants.experiment import ExperimentStatus
from app.constants.quality import (
    CRITICAL_DROP_POINTS,
    MAJOR_DROP_POINTS,
    MINOR_DROP_POINTS,
    PASS_THRESHOLD,
    GateMetric,
)
from app.core.exceptions import AppException, ConflictError, ResourceNotFoundError
from app.models.evaluation_job import EvaluationJob
from app.models.evaluation_score import EvaluationScore
from app.models.experiment import Experiment
from app.models.experiment_model import ExperimentModel
from app.models.project import Project
from app.models.quality import ProjectBaseline, QualityGate
from app.models.test_case import TestCase
from app.repositories.analytics_repository import AnalyticsRepository
from app.schemas.quality import (
    BaselineResponse,
    BaselineSet,
    CaseChange,
    CategoryDelta,
    GateCheckResponse,
    GateResult,
    MetricDelta,
    QualityGateCreate,
    QualityGateListResponse,
    QualityGateResponse,
    QualityGateUpdate,
    RegressionResponse,
    RunStats,
)
from app.services.activity import record_event


UNCATEGORIZED = "uncategorized"


def correctness_metric(experiment: Experiment) -> str:
    return "llm_judge" if "llm_judge" in experiment.metrics else experiment.metrics[0]


def severity(delta_points: float | None) -> str:
    """Severity of a drop; improvements and missing values are 'none'."""

    if delta_points is None or delta_points >= 0:
        return "none"

    drop = -delta_points

    if drop >= CRITICAL_DROP_POINTS:
        return "critical"
    if drop >= MAJOR_DROP_POINTS:
        return "major"
    if drop >= MINOR_DROP_POINTS:
        return "minor"
    return "none"


def _points(baseline: float | None, candidate: float | None) -> float | None:
    if baseline is None or candidate is None:
        return None
    return round((candidate - baseline) * 100, 6)


def _relative(baseline: float | None, candidate: float | None) -> float | None:
    if baseline is None or candidate is None or baseline == 0:
        return None
    return round((candidate - baseline) / baseline * 100, 6)


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


class QualityService:

    def __init__(self, db: Session) -> None:

        self.db = db
        self.analytics = AnalyticsRepository(db)

    # Lookups

    def _project(self, project_id: uuid.UUID) -> Project:
        project = self.db.get(Project, project_id)
        if project is None:
            raise ResourceNotFoundError("Project not found")
        return project

    def _experiment(self, experiment_id: uuid.UUID) -> Experiment:
        experiment = self.db.get(Experiment, experiment_id)
        if experiment is None:
            raise ResourceNotFoundError("Experiment not found")
        return experiment

    @staticmethod
    def _require_completed(experiment: Experiment, role: str) -> None:
        if experiment.status != ExperimentStatus.COMPLETED.value:
            raise ConflictError(f"The {role} experiment must be completed")

    def _gate(self, gate_id: uuid.UUID) -> QualityGate:
        gate = self.db.get(QualityGate, gate_id)
        if gate is None:
            raise ResourceNotFoundError("Quality gate not found")
        return gate

    # Baselines

    def set_baseline(self, project_id: uuid.UUID, data: BaselineSet) -> BaselineResponse:

        try:
            self._project(project_id)
            experiment = self._experiment(data.experiment_id)

            if experiment.project_id != project_id:
                raise ConflictError("Experiment does not belong to this project")

            self._require_completed(experiment, "baseline")

            self.db.execute(
                insert(ProjectBaseline)
                .values(project_id=project_id, experiment_id=experiment.id)
                .on_conflict_do_update(
                    index_elements=[ProjectBaseline.project_id],
                    set_={"experiment_id": experiment.id, "set_at": func.now()},
                )
            )

            record_event(
                self.db, event_type="project", action="baseline_set",
                resource_type="project", resource_id=project_id,
                project_id=project_id, experiment_id=experiment.id,
                message=f'Baseline set to experiment "{experiment.name}"',
            )

            self.db.commit()

        except Exception:
            self.db.rollback()
            raise

        return self.get_baseline(project_id)

    def get_baseline(self, project_id: uuid.UUID) -> BaselineResponse:

        self._project(project_id)
        baseline = self.db.get(ProjectBaseline, project_id, populate_existing=True)

        if baseline is None:
            raise ResourceNotFoundError("Project has no baseline")

        return BaselineResponse.model_validate(baseline)

    def list_baselines(self) -> list[BaselineResponse]:

        return [
            BaselineResponse.model_validate(row)
            for row in self.db.scalars(
                select(ProjectBaseline).order_by(ProjectBaseline.set_at.desc())
            )
        ]

    def clear_baseline(self, project_id: uuid.UUID) -> None:

        try:
            self._project(project_id)
            baseline = self.db.get(ProjectBaseline, project_id)

            if baseline is None:
                raise ResourceNotFoundError("Project has no baseline")

            self.db.delete(baseline)

            record_event(
                self.db, event_type="project", action="baseline_cleared",
                resource_type="project", resource_id=project_id,
                project_id=project_id, message="Baseline cleared",
            )

            self.db.commit()

        except Exception:
            self.db.rollback()
            raise

    def _baseline_experiment_id(self, project_id: uuid.UUID) -> uuid.UUID | None:
        baseline = self.db.get(ProjectBaseline, project_id)
        return baseline.experiment_id if baseline else None

    # Gates

    def list_gates(self, project_id: uuid.UUID | None = None) -> QualityGateListResponse:

        statement = select(QualityGate).order_by(QualityGate.created_at, QualityGate.name, QualityGate.id)

        if project_id is not None:
            self._project(project_id)
            statement = statement.where(QualityGate.project_id == project_id)

        return QualityGateListResponse(
            items=[QualityGateResponse.model_validate(g) for g in self.db.scalars(statement)]
        )

    def create_gate(self, project_id: uuid.UUID, data: QualityGateCreate) -> QualityGateResponse:

        try:
            self._project(project_id)

            gate = QualityGate(
                project_id=project_id,
                name=data.name,
                metric=data.metric.value,
                threshold=data.threshold,
                enabled=data.enabled,
            )
            self.db.add(gate)
            self.db.flush()
            self.db.refresh(gate)

            self._gate_event(gate, "created")
            self.db.commit()

            return QualityGateResponse.model_validate(gate)

        except Exception:
            self.db.rollback()
            raise

    def update_gate(self, gate_id: uuid.UUID, data: QualityGateUpdate) -> QualityGateResponse:

        try:
            gate = self._gate(gate_id)
            changes = data.model_dump(exclude_unset=True)

            if "threshold" in changes:
                # Re-validate the ratio bound against the gate's metric.
                try:
                    QualityGateCreate(
                        name=gate.name,
                        metric=gate.metric,
                        threshold=changes["threshold"],
                    )
                except ValidationError as exc:
                    raise AppException(
                        exc.errors()[0]["msg"].removeprefix("Value error, "),
                        status_code=422,
                        code="VALIDATION_ERROR",
                    ) from exc

            for field, value in changes.items():
                setattr(gate, field, value)

            self.db.flush()
            self.db.refresh(gate)

            self._gate_event(gate, "updated", {"fields": sorted(changes)})
            self.db.commit()

            return QualityGateResponse.model_validate(gate)

        except Exception:
            self.db.rollback()
            raise

    def delete_gate(self, gate_id: uuid.UUID) -> None:

        try:
            gate = self._gate(gate_id)
            self._gate_event(gate, "deleted")
            self.db.delete(gate)
            self.db.commit()

        except Exception:
            self.db.rollback()
            raise

    def _gate_event(self, gate: QualityGate, action: str, details: dict | None = None) -> None:

        record_event(
            self.db, event_type="project", action=f"quality_gate_{action}",
            resource_type="quality_gate", resource_id=gate.id,
            project_id=gate.project_id,
            message=f'Quality gate "{gate.name}" {action}',
            details={"metric": gate.metric, "threshold": gate.threshold, **(details or {})},
        )

    # Statistics

    def _case_scores(self, experiment: Experiment) -> list:
        """One row per job with its correctness score (None if unscored)."""

        metric = correctness_metric(experiment)

        return list(
            self.db.execute(
                select(
                    EvaluationJob.test_case_id,
                    ExperimentModel.llm_model_id,
                    EvaluationJob.status,
                    EvaluationScore.score,
                    TestCase.category,
                    TestCase.position,
                    TestCase.input,
                )
                .join(ExperimentModel, ExperimentModel.id == EvaluationJob.experiment_model_id)
                .join(TestCase, TestCase.id == EvaluationJob.test_case_id)
                .outerjoin(
                    EvaluationScore,
                    and_(
                        EvaluationScore.job_id == EvaluationJob.id,
                        EvaluationScore.metric == metric,
                    ),
                )
                .where(EvaluationJob.experiment_id == experiment.id)
            )
        )

    def run_stats(self, experiment: Experiment, cases: list | None = None) -> RunStats:

        metric = correctness_metric(experiment)
        cases = cases if cases is not None else self._case_scores(experiment)

        jobs = {row.status: row.count for row in self.analytics.job_counts(experiment.id, False)}
        total = sum(jobs.values())

        results = self.analytics.result_aggregates(experiment.id, False)
        result = results[0] if results and results[0].results else None

        means = {
            row.metric: (float(row.mean) if row.mean is not None else None)
            for row in self.analytics.score_aggregates(experiment.id, False)
        }

        passes = sum(1 for case in cases if case.score is not None and case.score >= PASS_THRESHOLD)

        return RunStats(
            correctness_metric=metric,
            correctness=means.get(metric),
            pass_rate=passes / total if total else None,
            error_rate=jobs.get("failed", 0) / total if total else None,
            latency_p95_ms=float(result.latency_p95) if result else None,
            cost_usd=Decimal(result.cost_total) if result and result.cost_total is not None else None,
            metric_means={m: means.get(m) for m in experiment.metrics},
        )

    # Gate evaluation

    def _evaluate(
        self,
        experiment: Experiment,
        stats: RunStats,
        baseline_stats: RunStats | None,
        baseline_id: uuid.UUID | None,
    ) -> GateCheckResponse:

        gates = self.db.scalars(
            select(QualityGate)
            .where(QualityGate.project_id == experiment.project_id, QualityGate.enabled.is_(True))
            .order_by(QualityGate.created_at, QualityGate.name, QualityGate.id)
        )

        results = [self._evaluate_gate(gate, stats, baseline_stats) for gate in gates]

        return GateCheckResponse(
            experiment_id=experiment.id,
            baseline_experiment_id=baseline_id,
            passed=all(r.status != "failed" for r in results),
            stats=stats,
            results=results,
        )

    @staticmethod
    def _evaluate_gate(gate: QualityGate, stats: RunStats, baseline: RunStats | None) -> GateResult:

        metric = GateMetric(gate.metric)

        def result(status, actual, reason):
            return GateResult(
                gate_id=gate.id, name=gate.name, metric=metric,
                threshold=gate.threshold, actual=actual, status=status, reason=reason,
            )

        if metric == GateMetric.CORRECTNESS_DROP_MAX:
            if baseline is None:
                return result("skipped", None, "No baseline to compare against")
            if baseline.correctness is None or stats.correctness is None:
                return result("failed", None, "Correctness is missing for the baseline or candidate")
            actual = (baseline.correctness - stats.correctness) * 100
        elif metric == GateMetric.COST_MAX_USD:
            if stats.cost_usd is None:
                return result("skipped", None, "Cost is unknown (model pricing not configured)")
            actual = float(stats.cost_usd)
        else:
            actual = {
                GateMetric.CORRECTNESS_MIN: stats.correctness,
                GateMetric.PASS_RATE_MIN: stats.pass_rate,
                GateMetric.LATENCY_MAX_MS: stats.latency_p95_ms,
                GateMetric.ERROR_RATE_MAX: stats.error_rate,
            }[metric]
            if actual is None:
                return result("failed", None, "No results to evaluate")

        is_min = metric.value.endswith("_min")
        passed = actual >= gate.threshold if is_min else actual <= gate.threshold
        sign = (">=" if is_min else "<=") if passed else ("<" if is_min else ">")

        return result("passed" if passed else "failed", actual, f"{actual:.4g} {sign} {gate.threshold:g}")

    def gate_check(self, experiment_id: uuid.UUID, record: bool = True) -> GateCheckResponse:
        """Evaluate the project's enabled gates; optionally record the outcome."""

        try:
            experiment = self._experiment(experiment_id)
            self._require_completed(experiment, "checked")

            baseline_id = self._baseline_experiment_id(experiment.project_id)
            baseline_stats = None

            if baseline_id is not None and baseline_id != experiment.id:
                baseline_stats = self.run_stats(self._experiment(baseline_id))
            else:
                baseline_id = None

            check = self._evaluate(experiment, self.run_stats(experiment), baseline_stats, baseline_id)
            failed = [r.name for r in check.results if r.status == "failed"]

            if not record:
                return check

            record_event(
                self.db, event_type="experiment",
                action="gate_check_passed" if check.passed else "gate_check_failed",
                severity="info" if check.passed else "error",
                resource_type="experiment", resource_id=experiment.id,
                project_id=experiment.project_id, experiment_id=experiment.id,
                message=(
                    "Quality gates passed" if check.passed
                    else f"Quality gates failed: {', '.join(failed)}"
                ),
                details={"results": {r.name: r.status for r in check.results}},
            )

            self.db.commit()

            return check

        except Exception:
            self.db.rollback()
            raise

    # Regression comparison

    def compare(self, baseline_id: uuid.UUID, candidate_id: uuid.UUID) -> RegressionResponse:

        baseline = self._experiment(baseline_id)
        candidate = self._experiment(candidate_id)

        if baseline.id == candidate.id:
            raise ConflictError("Baseline and candidate must be different experiments")
        if baseline.project_id != candidate.project_id:
            raise ConflictError("Experiments must belong to the same project")

        self._require_completed(baseline, "baseline")
        self._require_completed(candidate, "candidate")

        issues = []
        same_version = baseline.dataset_version_id == candidate.dataset_version_id

        if not same_version:
            issues.append("Experiments use different dataset versions; case-level comparison is unavailable")
        if correctness_metric(baseline) != correctness_metric(candidate):
            issues.append(
                f"Correctness is measured differently ({correctness_metric(baseline)} vs "
                f"{correctness_metric(candidate)})"
            )

        base_cases = self._case_scores(baseline)
        cand_cases = self._case_scores(candidate)
        base_stats = self.run_stats(baseline, base_cases)
        cand_stats = self.run_stats(candidate, cand_cases)

        deltas = [
            self._delta("correctness", base_stats.correctness, cand_stats.correctness),
            self._delta("pass_rate", base_stats.pass_rate, cand_stats.pass_rate),
        ]
        for metric in candidate.metrics:
            if metric in baseline.metrics:
                deltas.append(
                    self._delta(metric, base_stats.metric_means.get(metric), cand_stats.metric_means.get(metric))
                )

        newly_failed, improved, categories = [], [], []

        if same_version:
            newly_failed, improved = self._case_changes(base_cases, cand_cases)
            categories = self._category_deltas(base_cases, cand_cases)

        return RegressionResponse(
            baseline_id=baseline.id,
            candidate_id=candidate.id,
            compatible=not issues,
            issues=issues,
            deltas=deltas,
            newly_failed=newly_failed,
            improved=improved,
            category_deltas=categories,
            gate_check=self._evaluate(candidate, cand_stats, base_stats, baseline.id),
        )

    @staticmethod
    def _delta(metric: str, baseline: float | None, candidate: float | None) -> MetricDelta:

        points = _points(baseline, candidate)

        return MetricDelta(
            metric=metric, baseline=baseline, candidate=candidate,
            delta_points=points, delta_relative_pct=_relative(baseline, candidate),
            severity=severity(points),
        )

    @staticmethod
    def _case_changes(base_cases: list, cand_cases: list) -> tuple[list[CaseChange], list[CaseChange]]:

        def passed(row) -> bool:
            return row.score is not None and row.score >= PASS_THRESHOLD

        candidates = {(row.test_case_id, row.llm_model_id): row for row in cand_cases}
        newly_failed, improved = [], []

        for base in sorted(base_cases, key=lambda r: (r.position, str(r.llm_model_id))):

            cand = candidates.get((base.test_case_id, base.llm_model_id))

            if cand is None:
                continue

            change = CaseChange(
                test_case_id=base.test_case_id, llm_model_id=base.llm_model_id,
                position=base.position, input=base.input,
                baseline_score=base.score, candidate_score=cand.score,
            )

            if passed(base) and not passed(cand):
                newly_failed.append(change)
            elif passed(cand) and not passed(base):
                improved.append(change)

        return newly_failed, improved

    @staticmethod
    def _category_deltas(base_cases: list, cand_cases: list) -> list[CategoryDelta]:

        def by_category(rows) -> dict[str, list[float]]:
            grouped = defaultdict(list)
            for row in rows:
                if row.score is not None:
                    grouped[row.category or UNCATEGORIZED].append(row.score)
            return grouped

        base, cand = by_category(base_cases), by_category(cand_cases)

        return [
            CategoryDelta(
                category=category,
                baseline=_mean(base.get(category, [])),
                candidate=_mean(cand.get(category, [])),
                delta_points=_points(_mean(base.get(category, [])), _mean(cand.get(category, []))),
            )
            for category in sorted(set(base) | set(cand))
        ]
