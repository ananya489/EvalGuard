"""API-key authentication and project-scoped authorization (Module 13)."""

import contextlib

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from sqlalchemy import select

from app.core.config import settings
from app.models.activity_event import ActivityEvent
from app.models.api_key import ApiKey
from app.models.project import Project
from app.security import __main__ as cli
from app.security.keys import ApiKeyCreate, ApiKeyService, hash_key


BASE_URL = "/api/v1"


def bearer(key: str) -> dict:
    return {"Authorization": f"Bearer {key}"}


@pytest.fixture
def other_project(db_session):

    project = Project(name="Other team project")
    db_session.add(project)
    db_session.flush()

    return project


@pytest.fixture
def keys(db_session, experiment_resources, other_project):

    service = ApiKeyService(db_session)
    project_id = experiment_resources["project"].id

    def make(name, role, project=None):
        return service.create(ApiKeyCreate(name=name, role=role, project_id=project)).key

    return {
        "admin": make("Admin key", "admin"),
        "write": make("Team write", "write", project_id),
        "read": make("Team read", "read", project_id),
        "other": make("Other write", "write", other_project.id),
    }


# Authentication

def test_health_is_public(auth_client):

    assert auth_client.get(f"{BASE_URL}/health").status_code == 200
    assert auth_client.get(f"{BASE_URL}/ready").status_code == 200


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer nope"}, {"X-API-Key": "eg_wrong"}, {"Authorization": "Basic abc"}])
def test_missing_or_invalid_key_is_rejected(auth_client, keys, headers):

    response = auth_client.get(f"{BASE_URL}/projects", headers=headers)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"


def test_bearer_and_header_keys_work(auth_client, keys):

    assert auth_client.get(f"{BASE_URL}/projects", headers=bearer(keys["admin"])).status_code == 200
    assert auth_client.get(f"{BASE_URL}/projects", headers={"X-API-Key": keys["admin"]}).status_code == 200


def test_revoked_and_expired_keys_are_rejected(auth_client, db_session, keys):

    row = db_session.scalars(select(ApiKey).where(ApiKey.key_hash == hash_key(keys["write"]))).one()
    row.revoked_at = datetime.now(timezone.utc)

    expired = db_session.scalars(select(ApiKey).where(ApiKey.key_hash == hash_key(keys["read"]))).one()
    expired.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db_session.flush()

    assert auth_client.get(f"{BASE_URL}/auth/me", headers=bearer(keys["write"])).status_code == 401
    assert auth_client.get(f"{BASE_URL}/auth/me", headers=bearer(keys["read"])).status_code == 401


def test_keys_are_stored_hashed_and_track_last_use(auth_client, db_session, keys):

    row = db_session.scalars(select(ApiKey).where(ApiKey.name == "Team write")).one()

    assert row.key_hash == hash_key(keys["write"])
    assert keys["write"] not in (row.key_hash, row.key_prefix)
    assert keys["write"].startswith(row.key_prefix)
    assert row.last_used_at is None

    me = auth_client.get(f"{BASE_URL}/auth/me", headers=bearer(keys["write"])).json()

    db_session.refresh(row)
    assert row.last_used_at is not None
    assert me == {"key_id": str(row.id), "name": "Team write", "role": "write", "project_id": str(row.project_id)}


def test_auth_can_be_disabled_for_local_development(auth_client, monkeypatch):

    monkeypatch.setattr(settings, "AUTH_ENABLED", False)

    response = auth_client.get(f"{BASE_URL}/auth/me")

    assert response.status_code == 200
    assert response.json()["role"] == "admin"


# Project scoping

def test_admin_sees_every_project(auth_client, keys):

    body = auth_client.get(f"{BASE_URL}/projects", params={"limit": 100}, headers=bearer(keys["admin"])).json()

    assert body["total"] >= 2


def test_project_keys_only_list_their_project(auth_client, keys, experiment_resources):

    body = auth_client.get(f"{BASE_URL}/projects", headers=bearer(keys["write"])).json()

    assert [item["id"] for item in body["items"]] == [str(experiment_resources["project"].id)]
    assert body["total"] == 1


@pytest.mark.parametrize(
    "path",
    [
        "/projects/{other}",
        "/projects/{other}/datasets",
        "/projects/{other}/experiments",
        "/projects/{other}/history",
    ],
)
def test_other_projects_are_forbidden(auth_client, keys, other_project, path):

    response = auth_client.get(BASE_URL + path.format(other=other_project.id), headers=bearer(keys["write"]))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "PERMISSION_DENIED"


def test_nested_resources_resolve_to_their_project(auth_client, keys, created_experiment, experiment_resources):

    own = {
        "experiment": f"/experiments/{created_experiment.id}",
        "summary": f"/experiments/{created_experiment.id}/summary",
        "dataset": f"/datasets/{experiment_resources['dataset'].id}",
    }

    for path in own.values():
        assert auth_client.get(BASE_URL + path, headers=bearer(keys["write"])).status_code == 200
        assert auth_client.get(BASE_URL + path, headers=bearer(keys["other"])).status_code == 403


def test_missing_and_malformed_ids_keep_their_status(auth_client, keys):

    assert auth_client.get(f"{BASE_URL}/experiments/{uuid4()}", headers=bearer(keys["write"])).status_code == 404
    assert auth_client.get(f"{BASE_URL}/experiments/not-a-uuid", headers=bearer(keys["write"])).status_code == 422


def test_write_key_can_change_its_project(auth_client, keys, experiment_resources):

    project = experiment_resources["project"].id

    response = auth_client.patch(
        f"{BASE_URL}/projects/{project}", json={"description": "changed"}, headers=bearer(keys["write"])
    )

    assert response.status_code == 200


def test_read_key_cannot_change_data(auth_client, keys, experiment_resources, created_experiment):

    project = experiment_resources["project"].id

    patch = auth_client.patch(f"{BASE_URL}/projects/{project}", json={"description": "x"}, headers=bearer(keys["read"]))
    submit = auth_client.post(f"{BASE_URL}/experiments/{created_experiment.id}/submit", headers=bearer(keys["read"]))
    # Gate checks are allowed for read keys (CI); a draft returns 409 after authorization.
    check = auth_client.post(f"{BASE_URL}/experiments/{created_experiment.id}/gate-check", headers=bearer(keys["read"]))

    assert (patch.status_code, submit.status_code, check.status_code) == (403, 403, 409)


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("post", "/projects", {"name": "New project"}),
        ("delete", "/projects/{project}", None),
        ("post", "/models", {"name": "Model x", "provider": "ollama", "model_identifier": "x"}),
        ("post", "/models/{model}/deactivate", None),
        ("get", "/api-keys", None),
    ],
)
def test_admin_only_actions(auth_client, keys, experiment_resources, method, path, body):

    url = BASE_URL + path.format(project=experiment_resources["project"].id, model=experiment_resources["model"].id)
    kwargs = {"json": body} if body else {}

    response = getattr(auth_client, method)(url, headers=bearer(keys["write"]), **kwargs)

    assert response.status_code == 403


def test_project_keys_can_read_the_model_registry(auth_client, keys):

    assert auth_client.get(f"{BASE_URL}/models", headers=bearer(keys["read"])).status_code == 200


def test_compare_checks_the_baseline_project(auth_client, keys, created_experiment):

    response = auth_client.get(
        f"{BASE_URL}/regressions/compare",
        params={"baseline_id": str(created_experiment.id), "candidate_id": str(uuid4())},
        headers=bearer(keys["other"]),
    )

    assert response.status_code == 403


def test_activity_and_gates_are_scoped(auth_client, keys, experiment_resources, other_project):

    own, other = experiment_resources["project"].id, other_project.id

    auth_client.post(
        f"{BASE_URL}/projects/{other}/quality-gates",
        json={"name": "Other rule", "metric": "cost_max_usd", "threshold": 1},
        headers=bearer(keys["admin"]),
    )

    activity = auth_client.get(f"{BASE_URL}/activity", params={"limit": 100}, headers=bearer(keys["write"])).json()
    gates = auth_client.get(f"{BASE_URL}/quality-gates", headers=bearer(keys["write"])).json()

    assert all(item["project_id"] == str(own) for item in activity["items"])
    assert gates["items"] == []
    assert auth_client.get(f"{BASE_URL}/activity", params={"project_id": str(other)}, headers=bearer(keys["write"])).status_code == 403
    assert auth_client.get(f"{BASE_URL}/quality-gates", params={"project_id": str(other)}, headers=bearer(keys["write"])).status_code == 403


# Key management

def test_admin_key_lifecycle(auth_client, db_session, keys, experiment_resources):

    admin = bearer(keys["admin"])
    project = str(experiment_resources["project"].id)

    created = auth_client.post(
        f"{BASE_URL}/api-keys", json={"name": "CI pipeline", "role": "read", "project_id": project, "expires_in_days": 30}, headers=admin
    )
    body = created.json()

    assert created.status_code == 201
    assert body["key"].startswith(body["key_prefix"])
    assert body["expires_at"] is not None

    listed = auth_client.get(f"{BASE_URL}/api-keys", headers=admin).json()
    assert all("key" not in item for item in listed)
    assert "CI pipeline" in [item["name"] for item in listed]

    assert auth_client.get(f"{BASE_URL}/auth/me", headers=bearer(body["key"])).json()["role"] == "read"

    revoked = auth_client.post(f"{BASE_URL}/api-keys/{body['id']}/revoke", headers=admin)
    assert revoked.status_code == 200
    assert revoked.json()["revoked_at"] is not None
    assert auth_client.get(f"{BASE_URL}/auth/me", headers=bearer(body["key"])).status_code == 401

    actions = db_session.scalars(
        select(ActivityEvent.action).where(ActivityEvent.resource_id == body["id"])
    ).all()
    assert sorted(actions) == ["api_key_created", "api_key_revoked"]

    # The plaintext key never reaches the audit trail.
    details = db_session.scalars(select(ActivityEvent.details).where(ActivityEvent.event_type == "auth")).all()
    assert all(body["key"] not in str(d) for d in details)


def test_key_cannot_revoke_itself(auth_client, db_session, keys):

    me = auth_client.get(f"{BASE_URL}/auth/me", headers=bearer(keys["admin"])).json()

    response = auth_client.post(f"{BASE_URL}/api-keys/{me['key_id']}/revoke", headers=bearer(keys["admin"]))

    assert response.status_code == 409


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "Bad scope", "role": "write"},
        {"name": "Bad scope", "role": "admin", "project_id": str(uuid4())},
        {"name": "Bad role", "role": "owner"},
        {"name": "x", "role": "admin"},
    ],
)
def test_key_validation(auth_client, keys, payload):

    response = auth_client.post(f"{BASE_URL}/api-keys", json=payload, headers=bearer(keys["admin"]))

    assert response.status_code == 422


def test_key_for_missing_project(auth_client, keys):

    response = auth_client.post(
        f"{BASE_URL}/api-keys", json={"name": "Ghost", "role": "read", "project_id": str(uuid4())}, headers=bearer(keys["admin"])
    )

    assert response.status_code == 404


# Command line bootstrap

def test_cli_creates_a_working_admin_key(auth_client, db_session, monkeypatch, capsys):

    monkeypatch.setattr(cli, "SessionLocal", lambda: contextlib.nullcontext(db_session))
    monkeypatch.setattr(cli.engine, "dispose", lambda: None)

    assert cli.main(["create-key", "--name", "Bootstrap admin", "--role", "admin"]) == 0

    key = capsys.readouterr().out.strip().splitlines()[-1]

    assert auth_client.get(f"{BASE_URL}/auth/me", headers=bearer(key)).json()["name"] == "Bootstrap admin"


def test_cli_rejects_scoped_key_without_project():

    with pytest.raises(SystemExit):
        cli.main(["create-key", "--name", "Missing project", "--role", "write"])
