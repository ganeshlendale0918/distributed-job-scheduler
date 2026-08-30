from backend.app.services.health_service import HealthService


def test_database_health():
    result = HealthService.check_database()

    assert result == "healthy"


def test_redis_health():
    result = HealthService.check_redis()

    assert result == "healthy"


def test_health_check_structure():
    result = HealthService.check()

    assert "status" in result
    assert "services" in result
    assert "workers" in result

    assert "api" in result["services"]
    assert "database" in result["services"]
    assert "redis" in result["services"]

    assert "status" in result["workers"]
    assert "count" in result["workers"]
    assert "active" in result["workers"]


def test_health_check_database_and_redis():
    result = HealthService.check()

    assert result["services"]["database"] == "healthy"
    assert result["services"]["redis"] == "healthy"


def test_health_check_api_is_healthy():
    result = HealthService.check()

    assert result["services"]["api"] == "healthy"


def test_health_check_worker_count_is_valid():
    result = HealthService.check()

    assert isinstance(result["workers"]["count"], int)
    assert result["workers"]["count"] >= 0

    assert isinstance(result["workers"]["active"], list)