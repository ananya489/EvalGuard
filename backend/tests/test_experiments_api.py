from uuid import uuid4


BASE_URL = "/api/v1"


def test_create_experiment(
    client,
    experiment_resources,
    experiment_payload,
):

    project_id = experiment_resources["project"].id

    response = client.post(
        f"{BASE_URL}/projects/{project_id}/experiments",
        json=experiment_payload,
    )

    assert response.status_code == 201
    assert response.json()["status"] == "draft"
    assert response.json()["total_tasks"] == 2


def test_get_experiment(client, created_experiment):

    response = client.get(
        f"{BASE_URL}/experiments/{created_experiment.id}"
    )

    assert response.status_code == 200
    assert len(response.json()["models"]) == 1


def test_list_experiments(client, created_experiment):

    response = client.get(
        f"{BASE_URL}/projects/"
        f"{created_experiment.project_id}/experiments"
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_missing_experiment(client):

    response = client.get(
        f"{BASE_URL}/experiments/{uuid4()}"
    )

    assert response.status_code == 404


def test_invalid_experiment_id(client):

    response = client.get(
        f"{BASE_URL}/experiments/invalid-id"
    )

    assert response.status_code == 422


def test_update_experiment(client, created_experiment):

    response = client.patch(
        f"{BASE_URL}/experiments/{created_experiment.id}",
        json={"name": "Updated Experiment"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Experiment"


def test_cancel_experiment(client, created_experiment):

    response = client.post(
        f"{BASE_URL}/experiments/"
        f"{created_experiment.id}/cancel"
    )

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"


def test_delete_draft(client, created_experiment):

    response = client.delete(
        f"{BASE_URL}/experiments/{created_experiment.id}"
    )

    assert response.status_code == 204


def test_delete_cancelled_experiment(
    client,
    created_experiment,
):

    client.post(
        f"{BASE_URL}/experiments/"
        f"{created_experiment.id}/cancel"
    )

    response = client.delete(
        f"{BASE_URL}/experiments/{created_experiment.id}"
    )

    assert response.status_code == 409


def test_invalid_payload(
    client,
    experiment_resources,
    experiment_payload,
):

    project_id = experiment_resources["project"].id

    experiment_payload["models"] = []

    response = client.post(
        f"{BASE_URL}/projects/{project_id}/experiments",
        json=experiment_payload,
    )

    assert response.status_code == 422