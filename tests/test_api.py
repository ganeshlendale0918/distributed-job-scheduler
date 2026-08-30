from fastapi.testclient import TestClient

from backend.app.main import app


client = TestClient(app)


def test_root_endpoint():
    response = client.get("/")

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Distributed Job Scheduler API"
    assert data["status"] == "running"


def test_health_endpoint():
    response = client.get("/api/v1/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] in {
        "healthy",
        "degraded",
    }

    assert "services" in data
    assert "api" in data["services"]
    assert "redis" in data["services"]

    assert data["services"]["api"] == "healthy"


def test_health_endpoint_redis_is_healthy():
    response = client.get("/api/v1/health")

    assert response.status_code == 200

    data = response.json()

    assert data["services"]["redis"] == "healthy"


def test_metrics_endpoint():
    response = client.get("/api/v1/metrics")

    assert response.status_code == 200

    data = response.json()

    assert "jobs" in data
    assert "queues" in data

    assert "jobs_completed" in data["jobs"]
    assert "jobs_failed" in data["jobs"]
    assert "jobs_retried" in data["jobs"]
    assert "jobs_running" in data["jobs"]

    assert "pending" in data["queues"]
    assert "dead_letter" in data["queues"]


def test_metrics_values_are_non_negative():
    response = client.get("/api/v1/metrics")

    assert response.status_code == 200

    data = response.json()

    for value in data["jobs"].values():
        assert value >= 0

    for value in data["queues"].values():
        assert value >= 0


def test_docs_endpoint():
    response = client.get("/docs")

    assert response.status_code == 200
    assert "swagger" in response.text.lower()