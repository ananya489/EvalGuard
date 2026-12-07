from uuid import uuid4

from sqlalchemy import select

from app.db.session import SessionLocal

from app.models.dataset import Dataset
from app.models.dataset_version import DatasetVersion
from app.models.llm_model import LLMModel

from app.schemas.experiment import (
    ExperimentCreate,
    ExperimentModelCreate,
    ExperimentUpdate,
)

from app.constants.experiment import (
    ExperimentStatus,
    EvaluationMetric,
)

from app.services.experiment_service import ExperimentService
from app.core.exceptions import ConflictError


def main():

    with SessionLocal() as db:

        service = ExperimentService(db)

        # Find an existing dataset version

        version = db.scalars(
            select(DatasetVersion)
            .order_by(DatasetVersion.created_at.desc())
            .limit(1)
        ).first()

        if version is None:
            raise RuntimeError(
                "Create a dataset version first"
            )

        dataset = db.get(Dataset, version.dataset_id)

        # Find an active registered model

        model = db.scalars(
            select(LLMModel)
            .where(LLMModel.is_active.is_(True))
            .limit(1)
        ).first()

        if model is None:
            raise RuntimeError(
                "Register an active LLM model first"
            )

        model_id = model.id
        project_id = dataset.project_id

        original_temperature = model.default_temperature

        # Test 1: Create experiment

        payload = ExperimentCreate(
            name=f"Test Experiment {uuid4().hex[:8]}",
            description="Experiment integration verification",
            dataset_version_id=version.id,

            models=[
                ExperimentModelCreate(
                    llm_model_id=model_id,
                )
            ],

            metrics=[
                EvaluationMetric.EXACT_MATCH,
                EvaluationMetric.TOKEN_F1,
            ],

            system_prompt="Answer concisely.",
        )

        experiment = service.create_experiment(
            project_id=project_id,
            data=payload,
        )

        experiment_id = experiment.id

        assert experiment.status == ExperimentStatus.DRAFT
        assert len(experiment.models) == 1
        assert experiment.total_tasks == experiment.test_case_count

        print("PASS: Experiment created")
        print("Experiment ID:", experiment_id)
        print("Total tasks:", experiment.total_tasks)

        # Test 2: Verify configuration snapshot

        snapshot = experiment.models[0]

        assert snapshot.llm_model_id == model_id
        assert snapshot.temperature == original_temperature

        print("PASS: Configuration snapshot created")

        # Test 3: Verify snapshot preservation

        try:

            model = db.get(LLMModel, model_id)

            new_temperature = (
                0.8 if original_temperature != 0.8 else 0.2
            )

            model.default_temperature = new_temperature

            db.flush()

            detail = service.get_experiment_detail(
                experiment_id
            )

            assert (
                detail.models[0].temperature
                == original_temperature
            )

            print("Registry temperature:", new_temperature)
            print("Snapshot temperature:", detail.models[0].temperature)

            print("PASS: Snapshot preserved")

        finally:

            # Restore registry by rolling back temporary change
            db.rollback()

        # Test 4: Retrieve experiment

        detail = service.get_experiment_detail(
            experiment_id
        )

        assert detail.id == experiment_id

        print("PASS: Experiment retrieved")

        # Test 5: Update draft experiment

        updated = service.update_experiment(
            experiment_id=experiment_id,
            data=ExperimentUpdate(
                name="Updated Test Experiment"
            ),
        )

        assert updated.name == "Updated Test Experiment"

        print("PASS: Experiment updated")

        # Test 6: List experiments

        result = service.list_experiments(
            project_id=project_id,
            status=ExperimentStatus.DRAFT,
        )

        assert result.total >= 1

        print("PASS: Experiments listed")

        # Test 7: Cancel experiment

        cancelled = service.cancel_experiment(
            experiment_id
        )

        assert cancelled.status == ExperimentStatus.CANCELLED
        assert cancelled.completed_at is not None

        print("PASS: Experiment cancelled")

        # Test 8: Repeated cancellation

        repeated = service.cancel_experiment(
            experiment_id
        )

        assert repeated.completed_at == cancelled.completed_at

        print("PASS: Cancellation is idempotent")

        # Test 9: Reject update after cancellation

        try:

            service.update_experiment(
                experiment_id=experiment_id,
                data=ExperimentUpdate(
                    name="Invalid Update"
                ),
            )

        except ConflictError:

            print("PASS: Cancelled experiment update rejected")

        else:

            raise AssertionError("Invalid update accepted")

        # Test 10: Reject deletion after cancellation

        try:

            service.delete_experiment(experiment_id)

        except ConflictError:

            print("PASS: Cancelled experiment deletion rejected")

        else:

            raise AssertionError("Invalid deletion accepted")

        print("\nAll experiment integration checks passed.")


if __name__ == "__main__":
    main()