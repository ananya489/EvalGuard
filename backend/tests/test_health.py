from fastapi.testclient import TestClient

from app.main import app


def test_root_endpoint():

    with TestClient(app) as client:

        response = client.get("/")

        assert response.status_code == 200

        data = response.json()

        assert data["message"] == "Welcome to EvalGuard API"


def test_health_endpoint():

    with TestClient(app) as client:

        response = client.get("/api/v1/health")

        assert response.status_code == 200

        data = response.json()

        assert data["status"] == "healthy"


def test_readiness_endpoint():

    with TestClient(app) as client:

        response = client.get("/api/v1/ready")

        assert response.status_code == 200

        data = response.json()

        assert data["database"] == "connected"


def test_invalid_endpoint():

    with TestClient(app) as client:

        response = client.get("/invalid-endpoint")

        assert response.status_code == 404


def test_cors_preflight():

    with TestClient(app) as client:

        response = client.options(
            "/api/v1/health",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET"
            }
        )

        assert response.status_code == 200

        assert response.headers[
            "access-control-allow-origin"
        ] == "http://localhost:5173"
        