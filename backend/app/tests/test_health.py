from pymongo.errors import ServerSelectionTimeoutError

from app.routes import health as health_routes


def test_health_endpoint_returns_service_status() -> None:
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as test_client:
        response = test_client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "travelwallet-ai-api"}


def test_swagger_docs_and_frontend_cors_are_enabled() -> None:
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as test_client:
        docs_response = test_client.get("/docs")
        cors_response = test_client.options(
            "/api/v1/health",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )

    assert docs_response.status_code == 200
    assert cors_response.status_code == 200
    assert cors_response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_database_health_reports_connected(monkeypatch) -> None:
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.setattr(health_routes, "check_database_connection", lambda: None)

    with TestClient(app) as test_client:
        response = test_client.get("/api/v1/health/database")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": "travelwallet_ai",
        "connected": True,
    }


def test_database_health_reports_unavailable_without_leaking_uri(monkeypatch) -> None:
    from fastapi.testclient import TestClient
    from app.main import app

    def raise_connection_error() -> None:
        raise ServerSelectionTimeoutError("private connection detail")

    monkeypatch.setattr(health_routes, "check_database_connection", raise_connection_error)

    with TestClient(app) as test_client:
        response = test_client.get("/api/v1/health/database")

    assert response.status_code == 503
    assert response.json()["detail"] == {
        "status": "unavailable",
        "database": "travelwallet_ai",
        "connected": False,
    }
