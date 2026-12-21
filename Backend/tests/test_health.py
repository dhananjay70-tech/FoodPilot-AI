from fastapi.testclient import TestClient

from app.core import database
from app.main import app

client = TestClient(app)


def test_root() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {
        "message": "Welcome to FoodPilot AI",
        "status": "running",
    }


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "service": "FoodPilot AI API"}


def test_health_db_not_configured(monkeypatch) -> None:
    monkeypatch.setattr(database, "engine", None)
    response = client.get("/health/db")
    assert response.status_code == 503


def test_health_db_healthy(monkeypatch) -> None:
    def fake_verify() -> None:
        return None

    monkeypatch.setattr(database, "verify_connection", fake_verify)

    response = client.get("/health/db")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_health_db_unavailable(monkeypatch) -> None:
    def failing_verify() -> None:
        raise database.DatabaseUnavailableError("Database connection failed")

    monkeypatch.setattr(database, "verify_connection", failing_verify)

    response = client.get("/health/db")
    assert response.status_code == 503
