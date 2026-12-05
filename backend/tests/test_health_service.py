from unittest.mock import Mock

import pytest

from app.api.routes.health import get_health
from app.core.config import Settings
from app.services.health import firestore_is_available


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
