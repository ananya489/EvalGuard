
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app as fastapi_app
from app.security.deps import get_principal
from app.security.keys import Principal

TEST_ADMIN = Principal(key_id=None, name="test-admin", role="admin", project_id=None)

import app.models


@pytest.fixture(scope="session")
def test_engine():

    test_url = settings.TEST_DATABASE_URL

    # Prevent accidental use of the development database
    if (
        test_url.database == settings.DATABASE_URL.database
        or not test_url.database.endswith("_test")
    ):
        raise RuntimeError(
            "Unsafe test database configuration"
        )

    engine = create_engine(
        test_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5}
    )

    Base.metadata.create_all(bind=engine)

    yield engine

    Base.metadata.drop_all(bind=engine)

    engine.dispose()


@pytest.fixture
def db_session(test_engine):

    connection = test_engine.connect()

    transaction = connection.begin()

    TestingSessionLocal = sessionmaker(
        bind=connection,
        autoflush=False,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint"
    )

    session = TestingSessionLocal()

    try:
        yield session

    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def client(db_session):
    """Client authenticated as an admin, so feature tests skip key setup.

    Authentication itself is covered by tests using ``auth_client``.
    """

    def override_get_db():
        yield db_session

    fastapi_app.dependency_overrides[get_db] = override_get_db
    fastapi_app.dependency_overrides[get_principal] = lambda: TEST_ADMIN

    try:
        with TestClient(fastapi_app) as test_client:
            yield test_client

    finally:
        fastapi_app.dependency_overrides.pop(get_db, None)
        fastapi_app.dependency_overrides.pop(get_principal, None)


@pytest.fixture
def auth_client(db_session):
    """Client with real API-key authentication enforced."""

    def override_get_db():
        yield db_session

    fastapi_app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(fastapi_app) as test_client:
            yield test_client

    finally:
        fastapi_app.dependency_overrides.pop(get_db, None)

from uuid import uuid4

from app.models.project import Project
from app.models.dataset import Dataset
from app.models.dataset_version import DatasetVersion
from app.models.test_case import TestCase as DatasetCase
from app.models.llm_model import LLMModel

from app.schemas.experiment import ExperimentCreate
from app.services.experiment_service import ExperimentService


@pytest.fixture
def experiment_resources(db_session):

    project = Project(
        name="Experiment Test Project"
    )

    db_session.add(project)
    db_session.flush()

    dataset = Dataset(
        project_id=project.id,
        name="Experiment Test Dataset",
    )

    db_session.add(dataset)
    db_session.flush()

    version = DatasetVersion(
        dataset_id=dataset.id,
        version_number=1,
        source_format="json",
        checksum="a" * 64,
        test_case_count=2,
    )

    db_session.add(version)
    db_session.flush()

    db_session.add_all([
        DatasetCase(
            dataset_version_id=version.id,
            input="What is TCP?",
            expected_output="Transmission Control Protocol",
            position=1,
        ),
        DatasetCase(
            dataset_version_id=version.id,
            input="What is DNS?",
            expected_output="Domain Name System",
            position=2,
        ),
    ])

    model = LLMModel(
        name="Test Model",
        provider="ollama",
        model_identifier=f"test-{uuid4().hex}",
        default_temperature=0.3,
        default_max_tokens=1024,
        timeout_seconds=60,
        input_cost_per_million=0,
        output_cost_per_million=0,
        is_active=True,
    )

    db_session.add(model)
    db_session.flush()
    db_session.commit()

    return {
        "project": project,
        "dataset": dataset,
        "version": version,
        "model": model,
    }


@pytest.fixture
def created_experiment(
    db_session,
    experiment_resources,
    experiment_payload,
):

    service = ExperimentService(db_session)

    return service.create_experiment(
        project_id=experiment_resources["project"].id,
        data=ExperimentCreate(**experiment_payload),
    )
@pytest.fixture
def experiment_payload(experiment_resources):

    return {
        "name": "Test Experiment",
        "dataset_version_id": str(
            experiment_resources["version"].id
        ),
        "models": [
            {
                "llm_model_id": str(
                    experiment_resources["model"].id
                )
            }
        ],
        "metrics": ["exact_match", "token_f1"],
    }




# Module 6: durable job queue fixtures

import random

from app.services.job_queue_service import JobQueueService


class ZeroRandom(random.Random):
    """Deterministic RNG: retry jitter always yields the minimum delay."""

    def uniform(self, a, b):
        return a


@pytest.fixture
def queue_service(db_session):

    return JobQueueService(db_session, rng=ZeroRandom())


@pytest.fixture
def second_model(db_session):

    model = LLMModel(
        name="Second Test Model",
        provider="groq",
        model_identifier=f"test-{uuid4().hex}",
        default_temperature=0.1,
        default_max_tokens=512,
        timeout_seconds=30,
        is_active=True,
    )

    db_session.add(model)
    db_session.flush()

    return model


@pytest.fixture
def queued_experiment(db_session, created_experiment):

    return ExperimentService(db_session).submit_experiment(
        created_experiment.id
    )


# Committed-data fixtures for tests that need independent sessions
# (concurrency and worker tests). Data is deleted after each test.

from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.evaluation_job import EvaluationJob
from app.models.evaluation_result import EvaluationResult
from app.models.evaluation_score import EvaluationScore
from app.models.activity_event import ActivityEvent
from app.models.experiment import Experiment


CASE_COUNT = 20


def committed_session(engine):

    return Session(engine, expire_on_commit=False)


@pytest.fixture
def committed_experiment(test_engine):
    """Commit a draft experiment with CASE_COUNT cases and one model."""

    with committed_session(test_engine) as db:

        project = Project(name=f"Queue Concurrency {uuid4().hex[:8]}")
        db.add(project)
        db.flush()

        dataset = Dataset(project_id=project.id, name="Queue Dataset")
        db.add(dataset)
        db.flush()

        version = DatasetVersion(
            dataset_id=dataset.id,
            version_number=1,
            source_format="json",
            checksum="c" * 64,
            test_case_count=CASE_COUNT,
        )
        db.add(version)
        db.flush()

        db.add_all([
            DatasetCase(
                dataset_version_id=version.id,
                input=f"Question {position}",
                expected_output=f"Answer {position}",
                position=position,
            )
            for position in range(1, CASE_COUNT + 1)
        ])

        model = LLMModel(
            name="Concurrency Model",
            provider="ollama",
            model_identifier=f"test-{uuid4().hex}",
            input_cost_per_million=Decimal("1"),
            output_cost_per_million=Decimal("2"),
            is_active=True,
        )
        db.add(model)
        db.commit()

        project_id = project.id
        model_id = model.id

        experiment = ExperimentService(db).create_experiment(
            project_id=project_id,
            data=ExperimentCreate(
                name="Concurrency Experiment",
                dataset_version_id=version.id,
                models=[{"llm_model_id": model_id}],
                metrics=["exact_match"],
            ),
        )

    try:
        yield experiment.id

    finally:

        with committed_session(test_engine) as db:

            experiment_ids = select(Experiment.id).where(
                Experiment.project_id == project_id
            )
            dataset_ids = select(Dataset.id).where(
                Dataset.project_id == project_id
            )
            version_ids = select(DatasetVersion.id).where(
                DatasetVersion.dataset_id.in_(dataset_ids)
            )

            db.execute(
                delete(EvaluationScore).where(
                    EvaluationScore.experiment_id.in_(experiment_ids)
                )
            )
            db.execute(
                delete(EvaluationResult).where(
                    EvaluationResult.experiment_id.in_(experiment_ids)
                )
            )
            db.execute(
                delete(EvaluationJob).where(
                    EvaluationJob.experiment_id.in_(experiment_ids)
                )
            )
            db.execute(
                delete(Experiment).where(
                    Experiment.project_id == project_id
                )
            )
            db.execute(
                delete(DatasetCase).where(
                    DatasetCase.dataset_version_id.in_(version_ids)
                )
            )
            db.execute(
                delete(DatasetVersion).where(
                    DatasetVersion.dataset_id.in_(dataset_ids)
                )
            )
            db.execute(
                delete(Dataset).where(Dataset.project_id == project_id)
            )
            db.execute(delete(Project).where(Project.id == project_id))
            db.execute(delete(LLMModel).where(LLMModel.id == model_id))
            # Activity events have no foreign keys, so remove them explicitly.
            db.execute(
                delete(ActivityEvent).where(
                    (ActivityEvent.project_id == project_id)
                    | (ActivityEvent.resource_id == model_id)
                )
            )
            db.commit()


@pytest.fixture
def submitted_experiment(test_engine, committed_experiment):

    with committed_session(test_engine) as db:
        ExperimentService(db).submit_experiment(committed_experiment)

    return committed_experiment
