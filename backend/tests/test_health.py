from importlib.metadata import version

from fastapi.testclient import TestClient

from tests.conftest import ALLOWED_ORIGIN


def test_health_reports_running_service(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "IQIP API",
        "version": version("iqip-backend"),
    }


def test_health_rejects_unsupported_method(client: TestClient) -> None:
    assert client.post("/health").status_code == 405


def test_configured_frontend_origin_is_allowed(client: TestClient) -> None:
    response = client.get("/health", headers={"Origin": ALLOWED_ORIGIN})

    assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN


def test_unknown_origin_is_not_allowed(client: TestClient) -> None:
    response = client.get("/health", headers={"Origin": "http://unknown.test"})

    assert "access-control-allow-origin" not in response.headers
