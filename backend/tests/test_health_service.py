from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.api.routes.health import get_health
from app.core.config import Settings
from app.main import CORSFastAPI, app
from app.services.health import firestore_is_available


def test_public_health_route_needs_no_auth_or_firebase(monkeypatch: pytest.MonkeyPatch) -> None:
    def firebase_must_not_be_called(*_args, **_kwargs):
        pytest.fail("the public health route must not access Firebase")

    monkeypatch.setattr("app.services.firebase_admin.get_firebase_app", firebase_must_not_be_called)

    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_cors_allows_authorization_preflight_and_error_responses() -> None:
    allowed_origin = "https://baymax-licp.vercel.app"
    cors_app = CORSFastAPI(cors_origins=[allowed_origin], title="CORS test")

    def fail() -> None:
        raise RuntimeError("test-only failure")

    cors_app.add_api_route("/failure", fail)
    client = TestClient(cors_app, raise_server_exceptions=False)
    preflight = client.options(
        "/failure",
        headers={
            "Origin": allowed_origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    error = client.get("/failure", headers={"Origin": allowed_origin})

    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == allowed_origin
    assert "OPTIONS" in preflight.headers["access-control-allow-methods"]
    assert "authorization" in preflight.headers["access-control-allow-headers"].lower()
    assert error.status_code == 500
    assert error.headers["access-control-allow-origin"] == allowed_origin


def test_temporary_debug_route_returns_only_request_and_registered_paths() -> None:
    response = TestClient(app).get("/__debug")
    payload = response.json()

    assert response.status_code == 200
    assert set(payload) == {"path", "route_paths"}
    assert payload["path"] == "/__debug"
    assert isinstance(payload["route_paths"], list)
    assert "/health" in payload["route_paths"]
    assert "/api/v1/health" in payload["route_paths"]
    assert "/__debug" in payload["route_paths"]


def test_firestore_health_executes_a_minimal_query() -> None:
    client = Mock()

    assert firestore_is_available(client) is True
    client.collection.assert_called_once_with("users")
    client.collection.return_value.limit.return_value.get.assert_called_once_with()


@pytest.mark.parametrize("provider", ["ollama", "openai_compatible", "gemini"])
def test_health_response_exposes_configured_provider(monkeypatch: pytest.MonkeyPatch, provider: str) -> None:
    monkeypatch.setattr("app.api.routes.health.get_firestore_client", Mock())
    monkeypatch.setattr("app.api.routes.health.firestore_is_available", lambda _client: True)
    monkeypatch.setattr(
        "app.api.routes.health.get_settings",
        lambda: Settings(_env_file=None, llm_provider=provider),
    )

    response = get_health(Mock())

    assert response.llm_provider == provider
