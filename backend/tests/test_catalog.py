"""Cross-project dataset and experiment lists (Module 15)."""

from app.models.dataset_version import DatasetVersion
from app.models.project import Project
from app.models.dataset import Dataset
from app.security.keys import ApiKeyCreate, ApiKeyService


BASE_URL = "/api/v1"


def test_dataset_list_includes_latest_version(client, db_session, experiment_resources):

    dataset = experiment_resources["dataset"]
    db_session.add(DatasetVersion(
        dataset_id=dataset.id, version_number=2, source_format="csv",
        checksum="e" * 64, test_case_count=7,
    ))
    empty = Dataset(project_id=experiment_resources["project"].id, name="Empty dataset")
    db_session.add(empty)
    db_session.flush()

    body = client.get(f"{BASE_URL}/datasets", params={"limit": 100}).json()
    items = {item["id"]: item for item in body["items"]}

    assert items[str(dataset.id)]["version_count"] == 2
    assert items[str(dataset.id)]["latest_version_number"] == 2
    assert items[str(dataset.id)]["latest_source_format"] == "csv"
    assert items[str(dataset.id)]["latest_test_case_count"] == 7
    assert items[str(empty.id)]["version_count"] == 0
    assert items[str(empty.id)]["latest_version_id"] is None


def test_experiment_list_includes_models_dataset_and_progress(client, queue_service, queued_experiment, experiment_resources):

    handle = queue_service.claim_jobs("worker-1")[0]
    queue_service.complete_job(handle.id, handle.lease_token)

    body = client.get(f"{BASE_URL}/experiments").json()
    item = next(i for i in body["items"] if i["id"] == str(queued_experiment.id))

    assert item["dataset_id"] == str(experiment_resources["dataset"].id)
    assert item["dataset_version_number"] == 1
    assert [m["llm_model_id"] for m in item["models"]] == [str(experiment_resources["model"].id)]
    assert item["progress"] == {"total_jobs": 2, "finished": 1, "failed": 0, "progress_percent": 50.0}
    assert item["status"] == "running"


def test_experiment_list_filters(client, created_experiment, queued_experiment):

    drafts = client.get(f"{BASE_URL}/experiments", params={"status": "draft"}).json()
    queued = client.get(f"{BASE_URL}/experiments", params={"status": "queued"}).json()

    assert str(queued_experiment.id) not in [i["id"] for i in drafts["items"]]
    assert [i["id"] for i in queued["items"]] == [str(queued_experiment.id)]


def test_lists_are_scoped_to_the_key_project(auth_client, db_session, experiment_resources, created_experiment):

    other = Project(name="Hidden project")
    db_session.add(other)
    db_session.flush()
    db_session.add(Dataset(project_id=other.id, name="Hidden dataset"))
    db_session.flush()

    key = ApiKeyService(db_session).create(
        ApiKeyCreate(name="Team read", role="read", project_id=experiment_resources["project"].id)
    ).key
    headers = {"Authorization": f"Bearer {key}"}

    datasets = auth_client.get(f"{BASE_URL}/datasets", params={"limit": 100}, headers=headers).json()
    experiments = auth_client.get(f"{BASE_URL}/experiments", params={"limit": 100}, headers=headers).json()

    assert {i["project_id"] for i in datasets["items"]} == {str(experiment_resources["project"].id)}
    assert {i["project_id"] for i in experiments["items"]} == {str(experiment_resources["project"].id)}
    assert auth_client.get(f"{BASE_URL}/datasets", params={"project_id": str(other.id)}, headers=headers).status_code == 403
