
import json

from uuid import uuid4

import pytest


BASE_URL = "/api/v1"

CSV_CONTENT = (
    b"input,expected_output\n"
    b"Question,Answer\n"
)

JSON_CONTENT = (
    b'[{"input":"Question","expected_output":"Answer"}]'
)


@pytest.fixture
def project(client):

    response = client.post(
        f"{BASE_URL}/projects",
        json={"name": "Dataset API Test Project"}
    )

    assert response.status_code == 201

    return response.json()


@pytest.fixture
def dataset(client, project):

    response = client.post(
        f"{BASE_URL}/projects/{project['id']}/datasets",
        json={
            "name": "Test Dataset",
            "description": "API integration testing"
        }
    )

    assert response.status_code == 201

    return response.json()


def upload_version(
    client,
    dataset_id,
    content=CSV_CONTENT,
    filename="dataset.csv"
):

    return client.post(
        f"{BASE_URL}/datasets/{dataset_id}/versions",
        files={
            "file": (
                filename,
                content,
                "application/octet-stream"
            )
        },
        data={"notes": "Test upload"}
    )


def test_create_dataset(dataset, project):

    assert dataset["name"] == "Test Dataset"
    assert dataset["project_id"] == project["id"]
    assert "id" in dataset


def test_get_dataset(client, dataset):

    response = client.get(
        f"{BASE_URL}/datasets/{dataset['id']}"
    )

    assert response.status_code == 200
    assert response.json()["id"] == dataset["id"]


def test_list_datasets(client, project, dataset):

    response = client.get(
        f"{BASE_URL}/projects/{project['id']}/datasets"
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_update_dataset(client, dataset):

    response = client.patch(
        f"{BASE_URL}/datasets/{dataset['id']}",
        json={"name": "Updated Dataset"}
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Dataset"


def test_delete_empty_dataset(client, dataset):

    response = client.delete(
        f"{BASE_URL}/datasets/{dataset['id']}"
    )

    assert response.status_code == 204
    assert response.content == b""

    response = client.get(
        f"{BASE_URL}/datasets/{dataset['id']}"
    )

    assert response.status_code == 404


def test_upload_dataset(client, dataset):

    response = upload_version(
        client,
        dataset["id"]
    )

    assert response.status_code == 201

    version = response.json()

    assert version["version_number"] == 1
    assert version["test_case_count"] == 1
    assert version["source_format"] == "csv"
    assert len(version["checksum"]) == 64


def test_duplicate_upload(client, dataset):

    first = upload_version(client, dataset["id"])

    assert first.status_code == 201

    duplicate = upload_version(
        client,
        dataset["id"],
        JSON_CONTENT,
        "dataset.json"
    )

    assert duplicate.status_code == 409

    assert duplicate.json()["error"]["code"] == (
        "RESOURCE_CONFLICT"
    )


def test_list_versions(client, dataset):

    assert upload_version(
        client,
        dataset["id"]
    ).status_code == 201

    response = client.get(
        f"{BASE_URL}/datasets/{dataset['id']}/versions"
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_get_version(client, dataset):

    version = upload_version(
        client,
        dataset["id"]
    ).json()

    response = client.get(
        f"{BASE_URL}/datasets/{dataset['id']}"
        f"/versions/{version['id']}"
    )

    assert response.status_code == 200
    assert response.json()["id"] == version["id"]


def test_get_test_cases(client, dataset):

    content = json.dumps([
        {
            "input": "Question",
            "expected_output": "Answer",
            "metadata": {"difficulty": "easy"}
        }
    ]).encode("utf-8")

    upload = upload_version(
        client,
        dataset["id"],
        content,
        "dataset.json"
    )

    assert upload.status_code == 201

    version = upload.json()

    response = client.get(
        f"{BASE_URL}/datasets/{dataset['id']}"
        f"/versions/{version['id']}/test-cases"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["position"] == 1

    assert data["items"][0]["metadata"] == {
        "difficulty": "easy"
    }


def test_delete_versioned_dataset(client, dataset):

    assert upload_version(
        client,
        dataset["id"]
    ).status_code == 201

    response = client.delete(
        f"{BASE_URL}/datasets/{dataset['id']}"
    )

    assert response.status_code == 409


def test_nonexistent_dataset(client):

    response = client.get(
        f"{BASE_URL}/datasets/{uuid4()}"
    )

    assert response.status_code == 404


def test_invalid_dataset_uuid(client):

    response = client.get(
        f"{BASE_URL}/datasets/invalid-uuid"
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"name": ""},
        {"name": "AB"},
        {"name": None},
        {"name": "x" * 151},
    ]
)
def test_invalid_dataset_creation(
    client,
    project,
    payload
):

    response = client.post(
        f"{BASE_URL}/projects/{project['id']}/datasets",
        json=payload
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
    ]
)
def test_invalid_pagination(client, project, params):

    response = client.get(
        f"{BASE_URL}/projects/{project['id']}/datasets",
        params=params
    )

    assert response.status_code == 422


def test_unsupported_file_format(client, dataset):

    response = upload_version(
        client,
        dataset["id"],
        b"invalid content",
        "dataset.pdf"
    )

    assert response.status_code == 400


def test_invalid_test_case_upload(client, dataset):

    response = upload_version(
        client,
        dataset["id"],
        b'[{"input":"","expected_output":"Answer"}]',
        "invalid.json"
    )

    assert response.status_code == 422


def test_dataset_pagination(client, project):

    for i in range(5):

        response = client.post(
            f"{BASE_URL}/projects/{project['id']}/datasets",
            json={"name": f"Dataset {i}"}
        )

        assert response.status_code == 201

    response = client.get(
        f"{BASE_URL}/projects/{project['id']}/datasets",
        params={"limit": 2, "offset": 1}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 5
    assert len(data["items"]) == 2
    assert data["limit"] == 2
    assert data["offset"] == 1


def test_delete_project_containing_dataset(
    client,
    project,
    dataset,
):
    response = client.delete(
        f"{BASE_URL}/projects/{project['id']}"
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == (
        "RESOURCE_CONFLICT"
    )

    # Verify project still exists.
    response = client.get(
        f"{BASE_URL}/projects/{project['id']}"
    )
    assert response.status_code == 200

    # Verify dataset still exists.
    response = client.get(
        f"{BASE_URL}/datasets/{dataset['id']}"
    )
    assert response.status_code == 200


def test_delete_project_after_dataset_removal(
    client,
    project,
    dataset,
):
    response = client.delete(
        f"{BASE_URL}/datasets/{dataset['id']}"
    )
    assert response.status_code == 204

    response = client.delete(
        f"{BASE_URL}/projects/{project['id']}"
    )
    assert response.status_code == 204

    response = client.get(
        f"{BASE_URL}/projects/{project['id']}"
    )
    assert response.status_code == 404