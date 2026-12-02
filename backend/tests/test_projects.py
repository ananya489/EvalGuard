
from uuid import uuid4

import pytest


BASE_URL = "/api/v1/projects"


def create_test_project(
    client,
    name="Test Project",
    description="Testing project API"
):

    response = client.post(
        BASE_URL,
        json={
            "name": name,
            "description": description
        }
    )

    assert response.status_code == 201

    return response.json()


def test_create_project(client):

    project = create_test_project(client)

    assert project["name"] == "Test Project"
    assert project["description"] == "Testing project API"
    assert "id" in project
    assert "created_at" in project
    assert "updated_at" in project


def test_get_project(client):

    project = create_test_project(client)

    response = client.get(
        f"{BASE_URL}/{project['id']}"
    )

    assert response.status_code == 200
    assert response.json()["id"] == project["id"]
    assert response.json()["name"] == project["name"]


def test_list_projects(client):

    create_test_project(client, name="Project One")
    create_test_project(client, name="Project Two")

    response = client.get(BASE_URL)

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2
    assert len(data["items"]) == 2
    assert data["limit"] == 10
    assert data["offset"] == 0


def test_empty_project_list(client):

    response = client.get(BASE_URL)

    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total"] == 0


def test_project_pagination(client):

    for i in range(5):

        create_test_project(
            client,
            name=f"Project {i}"
        )

    response = client.get(
        BASE_URL,
        params={"limit": 2, "offset": 1}
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data["items"]) == 2
    assert data["total"] == 5
    assert data["limit"] == 2
    assert data["offset"] == 1


def test_update_project(client):

    project = create_test_project(client)

    response = client.patch(
        f"{BASE_URL}/{project['id']}",
        json={
            "name": "Updated Project"
        }
    )

    assert response.status_code == 200

    updated = response.json()

    assert updated["name"] == "Updated Project"

    assert (
        updated["description"]
        == project["description"]
    )

    assert updated["id"] == project["id"]

    assert (
        updated["created_at"]
        == project["created_at"]
    )


def test_remove_project_description(client):

    project = create_test_project(client)

    response = client.patch(
        f"{BASE_URL}/{project['id']}",
        json={"description": None}
    )

    assert response.status_code == 200
    assert response.json()["description"] is None


def test_delete_project(client):

    project = create_test_project(client)

    response = client.delete(
        f"{BASE_URL}/{project['id']}"
    )

    assert response.status_code == 204
    assert response.content == b""

    response = client.get(
        f"{BASE_URL}/{project['id']}"
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"name": "AB"},
        {"name": None},
        {"name": "A" * 151},
        {"name": "Test Project", "price": 500},
    ]
)
def test_invalid_project_creation(client, payload):

    response = client.post(
        BASE_URL,
        json=payload
    )

    assert response.status_code == 422

    assert (
        response.json()["error"]["code"]
        == "VALIDATION_ERROR"
    )


def test_invalid_project_uuid(client):

    response = client.get(
        f"{BASE_URL}/invalid-uuid"
    )

    assert response.status_code == 422


def test_nonexistent_project(client):

    response = client.get(
        f"{BASE_URL}/{uuid4()}"
    )

    assert response.status_code == 404

    assert (
        response.json()["error"]["code"]
        == "RESOURCE_NOT_FOUND"
    )


def test_update_nonexistent_project(client):

    response = client.patch(
        f"{BASE_URL}/{uuid4()}",
        json={"name": "Updated Project"}
    )

    assert response.status_code == 404


def test_delete_nonexistent_project(client):

    response = client.delete(
        f"{BASE_URL}/{uuid4()}"
    )

    assert response.status_code == 404


def test_update_project_with_null_name(client):

    project = create_test_project(client)

    response = client.patch(
        f"{BASE_URL}/{project['id']}",
        json={"name": None}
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
def test_invalid_pagination(client, params):

    response = client.get(
        BASE_URL,
        params=params
    )

    assert response.status_code == 422
