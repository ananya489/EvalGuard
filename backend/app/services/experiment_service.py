import uuid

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
            )

            experiment = self.repository.create(experiment)

            for snapshot in snapshots:
                snapshot.experiment_id = experiment.id

            self.model_repository.bulk_create(snapshots)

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