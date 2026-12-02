from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.exceptions import (
    register_exception_handlers,
    ResourceNotFoundError,
    ConflictError
)


exception_app= FastAPI()

register_exception_handlers(exception_app)


@exception_app.get("/missing-resource")
def missing_resource():

    raise ResourceNotFoundError("Project not found")


@exception_app.get("/duplicate-resource")
def duplicate_resource():

    raise ConflictError("Project already exists")


def test_resource_not_found():

    with TestClient(exception_app) as client:

        response = client.get("/missing-resource")

        assert response.status_code == 404

        assert response.json()["error"]["code"] == (
            "RESOURCE_NOT_FOUND"
        )


def test_resource_conflict():

    with TestClient(exception_app) as client:

        response = client.get("/duplicate-resource")

        assert response.status_code == 409

        assert response.json()["error"]["code"] == (
            "RESOURCE_CONFLICT"
        )