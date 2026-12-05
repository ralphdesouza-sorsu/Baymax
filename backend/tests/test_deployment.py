import base64
import json
import re
import tomllib
from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api.dependencies import AuthenticatedOwner
from app.api.routes.conversations import send_message
from app.core.config import Settings
from app.schemas.conversation import MessageCreate
from app.services import firebase_admin as firebase_service
from app.services.firebase_admin import _read_service_account_payload, get_firebase_app
from app.services import rate_limit


@pytest.mark.parametrize("encoding", ["raw", "base64"])
def test_service_account_json_environment_variable_is_supported(
    monkeypatch: pytest.MonkeyPatch,
    encoding: str,
) -> None:
    service_account = {
        "project_id": "baymax-test",
        "client_email": "test@example.com",
        "private_key": "first-line\\nsecond-line",
    }
    encoded_payload = json.dumps(service_account)
    if encoding == "base64":
        encoded_payload = base64.b64encode(encoded_payload.encode("utf-8")).decode("ascii")
    monkeypatch.setenv("FIREBASE_PROJECT_ID", "baymax-test")
    monkeypatch.setenv("FIREBASE_SERVICE_ACCOUNT_JSON", encoded_payload)
    settings = Settings(_env_file=None)

    expected = {**service_account, "private_key": "first-line\nsecond-line"}
    assert _read_service_account_payload(settings) == expected


def test_firebase_initialization_uses_parsed_json_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    service_account = {"project_id": "baymax-test", "client_email": "test@example.com"}
    settings = Settings(
        _env_file=None,
        firebase_project_id="baymax-test",
        firebase_service_account_json=json.dumps(service_account),
    )
    firebase_app = Mock(project_id="baymax-test")
    certificate = Mock(return_value=Mock(name="credential"))
    initialize = Mock(return_value=firebase_app)
    get_app = Mock(side_effect=[ValueError(), firebase_app])
    monkeypatch.setattr(firebase_service.firebase_admin, "get_app", get_app)
    monkeypatch.setattr(firebase_service.credentials, "Certificate", certificate)
    monkeypatch.setattr(firebase_service.firebase_admin, "initialize_app", initialize)

    result = get_firebase_app(settings)
    second_result = get_firebase_app(settings)

    assert result is firebase_app
    assert second_result is firebase_app
    certificate.assert_called_once_with(service_account)
    initialize.assert_called_once_with(
        certificate.return_value,
        options={"projectId": "baymax-test"},
    )
    assert get_app.call_count == 2


def test_vercel_zero_config_uses_app_main_entrypoint_without_path_rewrites() -> None:
    from fastapi import FastAPI

    from app.main import app

    backend_dir = Path(__file__).resolve().parents[1]
    client = TestClient(app)
    public_health = client.get("/health")
    versioned_health = client.get("/api/v1/health")
    docs = client.get("/docs")

    assert isinstance(app, FastAPI)
    assert public_health.status_code == 200
    assert public_health.json() == {"status": "ok"}
    assert versioned_health.status_code == 401
    assert versioned_health.json()["code"] == "AUTH_REQUIRED"
    assert docs.status_code == 200
    assert "text/html" in docs.headers["content-type"]
    assert not (backend_dir / "vercel.json").exists()
    assert not (backend_dir / "api" / "index.py").exists()


def test_runtime_dependencies_match_between_requirements_and_pyproject() -> None:
    backend_dir = Path(__file__).resolve().parents[1]
    requirements = [
        line.strip()
        for line in (backend_dir / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    project = tomllib.loads((backend_dir / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    pyproject_dependencies = project["dependencies"]

    def package_names(items: list[str]) -> set[str]:
        return {
            re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]*)", item).group(1).lower().replace("_", "-")
            for item in items
        }

    expected_runtime_packages = {
        "fastapi",
        "uvicorn",
        "starlette",
        "pydantic",
        "pydantic-settings",
        "python-dotenv",
        "httpx",
        "google-genai",
        "google-auth",
        "google-cloud-firestore",
        "firebase-admin",
    }
    assert project["requires-python"] == ">=3.12,<3.13"
    assert set(requirements) == set(pyproject_dependencies)
    assert package_names(requirements) == expected_runtime_packages
    assert not any(line.startswith(("-r", "-e")) for line in requirements)
    assert "sqlalchemy" not in package_names(requirements)
    assert "alembic" not in package_names(requirements)
    assert "psycopg" not in package_names(requirements)
    assert package_names(project["optional-dependencies"]["migration"]) == {
        "sqlalchemy",
        "alembic",
        "psycopg",
    }


def test_service_account_secret_file_takes_precedence_over_json(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    service_account = {"project_id": "baymax-test", "client_email": "file@example.com"}
    secret_file = tmp_path / "firebase-service-account.json"
    secret_file.write_text(json.dumps(service_account), encoding="utf-8")
    monkeypatch.setenv("FIREBASE_PROJECT_ID", "baymax-test")
    monkeypatch.setenv("FIREBASE_SERVICE_ACCOUNT_PATH", str(secret_file))
    monkeypatch.setenv("FIREBASE_SERVICE_ACCOUNT_JSON", '{"project_id":"wrong-project"}')
    settings = Settings(_env_file=None)

    assert _read_service_account_payload(settings) == service_account


def test_cors_origins_accept_comma_separated_values_without_trailing_slashes() -> None:
    settings = Settings(
        _env_file=None,
        backend_cors_origins=" https://baymax-licp.vercel.app/ , https://preview.example.com ",
    )

    assert settings.cors_origins == [
        "https://baymax-licp.vercel.app",
        "https://preview.example.com",
    ]


def test_default_cors_origins_include_production_frontend(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BACKEND_CORS_ORIGINS", raising=False)
    settings = Settings(_env_file=None)

    assert settings.cors_origins == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "https://baymax-licp.vercel.app",
    ]


def test_cors_origins_environment_variable_overrides_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BACKEND_CORS_ORIGINS", " https://custom-frontend.example.com/ ")
    settings = Settings(_env_file=None)

    assert settings.cors_origins == ["https://custom-frontend.example.com"]


def test_chat_rate_limit_is_per_user_and_resets_after_one_minute(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [100.0]
    monkeypatch.setattr(rate_limit, "monotonic", lambda: now[0])
    monkeypatch.setattr(rate_limit, "_rate_windows", {})
    monkeypatch.setattr(rate_limit, "_last_cleanup", 0.0)

    for _ in range(rate_limit.CHAT_REQUESTS_PER_MINUTE):
        rate_limit.enforce_chat_rate_limit("owner-1")
    rate_limit.enforce_chat_rate_limit("owner-2")

    with pytest.raises(HTTPException) as limited:
        rate_limit.enforce_chat_rate_limit("owner-1")
    assert limited.value.status_code == 429
    assert limited.value.headers["Retry-After"] == "60"

    now[0] += rate_limit.CHAT_RATE_WINDOW_SECONDS
    rate_limit.enforce_chat_rate_limit("owner-1")


def test_chat_route_limits_authenticated_user_before_firestore(monkeypatch: pytest.MonkeyPatch) -> None:
    limiter = Mock(
        side_effect=HTTPException(
            status_code=429,
            detail={"code": "CHAT_RATE_LIMITED", "message": "Please wait."},
        )
    )
    firestore_client = Mock()
    monkeypatch.setattr("app.api.routes.conversations.enforce_chat_rate_limit", limiter)
    monkeypatch.setattr("app.api.routes.conversations.get_firestore_client", firestore_client)

    with pytest.raises(HTTPException) as limited:
        send_message(
            "conversation-1",
            MessageCreate(content="test message"),
            AuthenticatedOwner(uid="owner-1", email="", display_name=""),
        )

    assert limited.value.status_code == 429
    limiter.assert_called_once_with("owner-1")
    firestore_client.assert_not_called()
