import uuid

from pydantic import ValidationError

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.exceptions import (
    ResourceNotFoundError,
    ConflictError,
)

from app.constants.experiment import (
    ExperimentStatus,
    can_transition,
)

from app.constants.job import JobStatus

from app.core.config import settings

from app.services.activity import record_event

from app.models.experiment import Experiment
from app.models.experiment_model import ExperimentModel
from app.models.project import Project
from app.models.dataset import Dataset
from app.models.dataset_version import DatasetVersion
from app.models.llm_model import LLMModel

from app.repositories.experiment_repository import (
    ExperimentRepository,
)

from app.repositories.experiment_model_repository import (
    ExperimentModelRepository,
)

from app.repositories.evaluation_job_repository import (
    EvaluationJobRepository,
)

from app.schemas.evaluation_job import (
    EvaluationJobListResponse,
    EvaluationJobResponse,
    ExperimentProgressResponse,
)

from app.schemas.experiment import (
    ExperimentCreate,
    ExperimentUpdate,
    ExperimentResponse,
    ExperimentDetailResponse,
    ExperimentModelResponse,
    ExperimentListResponse,
)


class ExperimentService:

    def __init__(self, db: Session) -> None:

        self.db = db
        self.repository = ExperimentRepository(db)
        self.model_repository = ExperimentModelRepository(db)
        self.job_repository = EvaluationJobRepository(db)

    def create_experiment(
        self,
        project_id: uuid.UUID,
        data: ExperimentCreate,
        parent_experiment_id: uuid.UUID | None = None,
    ) -> ExperimentDetailResponse:

        try:

            project = self.db.get(Project, project_id)

            if project is None:
                raise ResourceNotFoundError(
                    "Project not found"
                )

            version = self.db.get(
                DatasetVersion,
                data.dataset_version_id,
            )

            if version is None:
                raise ResourceNotFoundError(
                    "Dataset version not found"
                )

            dataset = self.db.get(
                Dataset,
                version.dataset_id,
            )

            if dataset is None:
                raise ResourceNotFoundError(
                    "Dataset not found"
                )

            if dataset.project_id != project_id:
                raise ConflictError(
                    "Dataset does not belong to this project"
                )

            snapshots = []

            for selection in data.models:

                model = self.db.get(
                    LLMModel,
                    selection.llm_model_id,
                )

                if model is None:
                    raise ResourceNotFoundError(
                        f"Model {selection.llm_model_id} not found"
                    )

                if not model.is_active:
                    raise ConflictError(
                        f"Model {model.name} is inactive"
                    )

                snapshots.append(
                    ExperimentModel(
                        llm_model_id=model.id,
                        model_name=model.name,
                        provider=model.provider,
                        model_identifier=model.model_identifier,

                        temperature=(
                            selection.temperature
                            if selection.temperature is not None
                            else model.default_temperature
                        ),

                        max_tokens=(
                            selection.max_tokens
                            if selection.max_tokens is not None
                            else model.default_max_tokens
                        ),

                        timeout_seconds=(
                            selection.timeout_seconds
                            if selection.timeout_seconds is not None
                            else model.timeout_seconds
                        ),

                        input_cost_per_million=(
                            model.input_cost_per_million
                        ),

                        output_cost_per_million=(
                            model.output_cost_per_million
                        ),
                    )
                )

            judge = None

            if data.judge_model_id is not None:

                judge = self.db.get(LLMModel, data.judge_model_id)

                if judge is None:
                    raise ResourceNotFoundError(
                        f"Judge model {data.judge_model_id} not found"
                    )

                if not judge.is_active:
                    raise ConflictError(
                        f"Judge model {judge.name} is inactive"
                    )

            experiment = Experiment(
                project_id=project_id,
                dataset_version_id=version.id,
                name=data.name,
                description=data.description,
                status=ExperimentStatus.DRAFT.value,
                metrics=[
                    metric.value for metric in data.metrics
                ],
                system_prompt=data.system_prompt,
                test_case_count=version.test_case_count,
                total_tasks=(
                    version.test_case_count * len(snapshots)
                ),
                judge_llm_model_id=judge.id if judge else None,
                judge_provider=judge.provider if judge else None,
                judge_model_identifier=(
                    judge.model_identifier if judge else None
                ),
                judge_timeout_seconds=(
                    min(judge.timeout_seconds, 600) if judge else None
                ),
                parent_experiment_id=parent_experiment_id,
            )

            experiment = self.repository.create(experiment)

            for snapshot in snapshots:
                snapshot.experiment_id = experiment.id

            self.model_repository.bulk_create(snapshots)

            record_event(
                self.db, event_type="experiment",
                action="rerun_created" if parent_experiment_id else "created",
                resource_type="experiment", resource_id=experiment.id,
                project_id=project_id, experiment_id=experiment.id,
                message=(
                    f'Experiment "{experiment.name}" created'
                    + (" as a rerun" if parent_experiment_id else "")
                ),
                details={
                    "models": len(snapshots),
                    "total_tasks": experiment.total_tasks,
                    "metrics": experiment.metrics,
                    **(
                        {"parent_experiment_id": str(parent_experiment_id)}
                        if parent_experiment_id else {}
                    ),
                },
            )

            response = self._build_detail_response(experiment)

            self.db.commit()

            return response

        except Exception:
            self.db.rollback()
            raise

    def get_experiment(
        self,
        experiment_id: uuid.UUID,
    ) -> Experiment:

        experiment = self.repository.get_by_id(experiment_id)

        if experiment is None:
            raise ResourceNotFoundError(
                "Experiment not found"
            )

        return experiment

    def get_experiment_detail(
        self,
        experiment_id: uuid.UUID,
    ) -> ExperimentDetailResponse:

        experiment = self.get_experiment(experiment_id)

        return self._build_detail_response(experiment)

    def list_experiments(
        self,
        project_id: uuid.UUID,
        limit: int = 10,
        offset: int = 0,
        status: ExperimentStatus | None = None,
    ) -> ExperimentListResponse:

        if self.db.get(Project, project_id) is None:
            raise ResourceNotFoundError(
                "Project not found"
            )

        experiments = self.repository.list(
            project_id=project_id,
            limit=limit,
            offset=offset,
            status=status,
        )

        total = self.repository.count(
            project_id=project_id,
            status=status,
        )

        return ExperimentListResponse(
            items=[
                ExperimentResponse.model_validate(experiment)
                for experiment in experiments
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    def update_experiment(
        self,
        experiment_id: uuid.UUID,
        data: ExperimentUpdate,
    ) -> ExperimentDetailResponse:

        try:

            experiment = self._get_locked_experiment(
                experiment_id
            )

            if experiment.status != ExperimentStatus.DRAFT:
                raise ConflictError(
                    "Only draft experiments can be updated"
                )

            experiment = self.repository.update(
                experiment=experiment,
                data=data,
            )

            self._event(
                experiment, "updated",
                f'Experiment "{experiment.name}" updated',
                details={"fields": sorted(data.model_dump(exclude_unset=True))},
            )

            response = self._build_detail_response(experiment)

            self.db.commit()

            return response

        except Exception:
            self.db.rollback()
            raise

    def delete_experiment(
        self,
        experiment_id: uuid.UUID,
    ) -> None:

        try:

            experiment = self._get_locked_experiment(
                experiment_id
            )

            if experiment.status != ExperimentStatus.DRAFT:
                raise ConflictError(
                    "Only draft experiments can be deleted"
                )

            self._event(
                experiment, "deleted",
                f'Draft experiment "{experiment.name}" deleted',
            )

            self.repository.delete(experiment)

            self.db.commit()

        except Exception:
            self.db.rollback()
            raise

    def cancel_experiment(
        self,
        experiment_id: uuid.UUID,
    ) -> ExperimentDetailResponse:
        """Cancel a draft, queued or running experiment.

        Active jobs are cancelled in the same transaction and their leases
        revoked, so workers still holding them can no longer report.
        Cancelling an already cancelled experiment is a no-op.
        """

        try:

            experiment = self._get_locked_experiment(
                experiment_id
            )

            current_status = ExperimentStatus(
                experiment.status
            )

            if current_status == ExperimentStatus.CANCELLED:

                response = self._build_detail_response(
                    experiment
                )

                self.db.commit()

                return response

            if not can_transition(
                current_status,
                ExperimentStatus.CANCELLED,
            ):
                raise ConflictError(
                    "Finished experiments cannot be cancelled"
                )

            if current_status != ExperimentStatus.DRAFT:
                self.job_repository.cancel_active_for_experiment(
                    experiment.id
                )

            experiment.status = ExperimentStatus.CANCELLED.value

            experiment.completed_at = datetime.now(
                timezone.utc
            )

            self._event(
                experiment, "cancelled",
                f'Experiment "{experiment.name}" cancelled',
                severity="warning",
                details={"previous_status": current_status.value},
            )

            self.db.flush()
            self.db.refresh(experiment)

            response = self._build_detail_response(experiment)

            self.db.commit()

            return response

        except Exception:
            self.db.rollback()
            raise

    def submit_experiment(
        self,
        experiment_id: uuid.UUID,
    ) -> ExperimentDetailResponse:
        """Atomically enqueue one job per (model snapshot, test case).

        Either every job is created and the experiment becomes queued, or
        nothing changes.
        """

        try:

            experiment = self._get_locked_experiment(
                experiment_id
            )

            current_status = ExperimentStatus(
                experiment.status
            )

            if current_status != ExperimentStatus.DRAFT:
                raise ConflictError(
                    "Only draft experiments can be submitted"
                )

            created = self.job_repository.create_for_experiment(
                experiment_id=experiment.id,
                dataset_version_id=experiment.dataset_version_id,
                max_attempts=settings.JOB_MAX_ATTEMPTS,
            )

            if created != experiment.total_tasks:
                raise ConflictError(
                    "Experiment workload does not match its "
                    "dataset version and model snapshots"
                )

            experiment.status = ExperimentStatus.QUEUED.value

            self._event(
                experiment, "submitted",
                f'Experiment "{experiment.name}" submitted '
                f"({created} jobs queued)",
                details={"jobs": created},
            )

            self.db.flush()
            self.db.refresh(experiment)

            response = self._build_detail_response(experiment)

            self.db.commit()

            return response

        except Exception:
            self.db.rollback()
            raise

    def get_progress(
        self,
        experiment_id: uuid.UUID,
    ) -> ExperimentProgressResponse:

        experiment = self.get_experiment(experiment_id)

        counts = self.job_repository.count_by_status(
            experiment.id
        )

        total = sum(counts.values())

        finished = sum(
            counts.get(status.value, 0)
            for status in (
                JobStatus.SUCCEEDED,
                JobStatus.FAILED,
                JobStatus.CANCELLED,
            )
        )

        return ExperimentProgressResponse(
            experiment_id=experiment.id,
            experiment_status=experiment.status,
            total_jobs=total,
            queued=counts.get(JobStatus.QUEUED.value, 0),
            running=counts.get(JobStatus.RUNNING.value, 0),
            succeeded=counts.get(JobStatus.SUCCEEDED.value, 0),
            failed=counts.get(JobStatus.FAILED.value, 0),
            cancelled=counts.get(JobStatus.CANCELLED.value, 0),
            finished=finished,
            progress_percent=(
                round(finished * 100 / total, 2) if total else 0.0
            ),
        )

    def list_jobs(
        self,
        experiment_id: uuid.UUID,
        limit: int = 10,
        offset: int = 0,
        status: JobStatus | None = None,
    ) -> EvaluationJobListResponse:

        experiment = self.get_experiment(experiment_id)

        jobs = self.job_repository.list(
            experiment_id=experiment.id,
            limit=limit,
            offset=offset,
            status=status,
        )

        total = self.job_repository.count(
            experiment_id=experiment.id,
            status=status,
        )

        return EvaluationJobListResponse(
            items=[
                EvaluationJobResponse.model_validate(job)
                for job in jobs
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    def rerun_experiment(
        self,
        experiment_id: uuid.UUID,
    ) -> ExperimentDetailResponse:
        """Create a new draft that repeats an experiment's configuration.

        Copies the dataset version, metrics, system prompt, judge and each
        model snapshot's temperature, max tokens and timeout. Registry
        models must still exist and be active, exactly as at creation.
        """

        source = self.get_experiment(experiment_id)

        snapshots = self.model_repository.list_by_experiment(source.id)

        suffix = " (rerun)"
        base = source.name[: 150 - len(suffix)]

        try:
            data = self._rerun_payload(source, snapshots, base + suffix)
        except ValidationError as exc:
            raise ConflictError(
                "Experiment configuration can no longer be rerun: "
                + exc.errors()[0]["msg"]
            ) from exc

        return self.create_experiment(
            project_id=source.project_id,
            data=data,
            parent_experiment_id=source.id,
        )

    @staticmethod
    def _rerun_payload(source, snapshots, name: str) -> ExperimentCreate:

        return ExperimentCreate(
            name=name,
            description=source.description,
            dataset_version_id=source.dataset_version_id,
            models=[
                {
                    "llm_model_id": snapshot.llm_model_id,
                    "temperature": snapshot.temperature,
                    "max_tokens": snapshot.max_tokens,
                    "timeout_seconds": snapshot.timeout_seconds,
                }
                for snapshot in snapshots
            ],
            metrics=source.metrics,
            system_prompt=source.system_prompt,
            judge_model_id=source.judge_llm_model_id,
        )

    def _event(
        self,
        experiment: Experiment,
        action: str,
        message: str,
        severity: str = "info",
        details: dict | None = None,
    ) -> None:

        record_event(
            self.db, event_type="experiment", action=action,
            severity=severity, resource_type="experiment",
            resource_id=experiment.id, project_id=experiment.project_id,
            experiment_id=experiment.id, message=message, details=details,
        )

    def _get_locked_experiment(
        self,
        experiment_id: uuid.UUID,
    ) -> Experiment:

        experiment = self.repository.get_for_update(
            experiment_id
        )

        if experiment is None:
            raise ResourceNotFoundError(
                "Experiment not found"
            )

        return experiment

    def _build_detail_response(
        self,
        experiment: Experiment,
    ) -> ExperimentDetailResponse:

        models = self.model_repository.list_by_experiment(
            experiment.id
        )

        return ExperimentDetailResponse(
            **ExperimentResponse.model_validate(
                experiment
            ).model_dump(),

            models=[
                ExperimentModelResponse.model_validate(model)
                for model in models
            ],
        )