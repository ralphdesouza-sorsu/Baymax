import logging
import time
from collections.abc import Callable, Sequence
from typing import TypeVar

import httpx
from google import genai
from google.genai import errors, types

from app.core.config import Settings
from app.schemas.ai import ChatMessage


class AIProviderError(Exception):
    def __init__(self, code: str, message: str, status_code: int) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


Result = TypeVar("Result")
LOGGER = logging.getLogger(__name__)
OLLAMA_REQUEST_TIMEOUT_SECONDS = 120.0
OPENAI_COMPATIBLE_REQUEST_TIMEOUT_SECONDS = 60.0

RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "reply": {
            "type": "STRING",
            "description": "A natural reply that follows the system instructions.",
        },
        "memory_ids_used": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "Exact memory_id values used from the saved memories, or an empty array.",
        },
    },
    "required": ["reply", "memory_ids_used"],
}

OLLAMA_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "reply": {
            "type": "string",
            "description": "A natural reply that follows the system instructions.",
        },
        "memory_ids_used": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Exact memory_id values used from the saved memories, or an empty array.",
        },
    },
    "required": ["reply", "memory_ids_used"],
}


def _client(settings: Settings) -> genai.Client:
    if not settings.gemini_api_key:
        raise AIProviderError("AI_NOT_CONFIGURED", "Gemini is not configured on the server.", 503)
    return genai.Client(api_key=settings.gemini_api_key)


def _with_rate_limit_retry(operation: Callable[[], Result]) -> Result:
    for attempt in range(3):
        try:
            return operation()
        except errors.APIError as error:
            if error.code == 429 and attempt < 2:
                time.sleep(0.5 * (2**attempt))
                continue
            if error.code == 429:
                raise AIProviderError(
                    "AI_RATE_LIMITED",
                    "Gemini is busy right now. Please try again in a moment.",
                    429,
                ) from None
            raise AIProviderError("AI_PROVIDER_ERROR", "Gemini could not complete this request.", 502) from None
    raise AIProviderError("AI_PROVIDER_ERROR", "Gemini could not complete this request.", 502)


def _log_ollama_error(error: Exception, status: int | None = None) -> None:
    LOGGER.warning(
        "Ollama request failed: type=%s status=%s",
        type(error).__name__,
        status,
    )


def _generate_ollama(
    settings: Settings,
    *,
    system_prompt: str,
    history: Sequence[ChatMessage],
    user_message: str,
) -> str:
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(
        {"role": "assistant" if message.role == "model" else message.role, "content": message.content}
        for message in history
    )
    messages.append({"role": "user", "content": user_message})
    payload = {
        "model": settings.ollama_model,
        "messages": messages,
        "stream": False,
        "format": OLLAMA_RESPONSE_SCHEMA,
        "options": {"num_ctx": settings.ollama_num_ctx, "temperature": 0.7},
    }
    if settings.app_env == "development":
        LOGGER.warning(
            "Ollama prompt stats: message_count=%d chars=%d",
            len(messages),
            sum(len(message["content"]) for message in messages),
        )

    try:
        response = httpx.post(
            f"{settings.ollama_base_url.rstrip('/')}/api/chat",
            json=payload,
            timeout=OLLAMA_REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
    except httpx.ConnectError as error:
        _log_ollama_error(error)
        raise AIProviderError(
            "AI_PROVIDER_UNAVAILABLE",
            "The local AI isn't running. Start Ollama and try again.",
            503,
        ) from None
    except httpx.TimeoutException as error:
        _log_ollama_error(error)
        raise AIProviderError(
            "AI_PROVIDER_TIMEOUT",
            "The local AI is taking longer than expected. Please try again.",
            504,
        ) from None
    except httpx.HTTPStatusError as error:
        status = error.response.status_code
        _log_ollama_error(error, status)
        if status == 404:
            raise AIProviderError(
                "AI_MODEL_UNAVAILABLE",
                "The configured local AI model was not found. Pull the model in Ollama and try again.",
                503,
            ) from None
        raise AIProviderError(
            "AI_PROVIDER_ERROR",
            "The local AI could not complete this request. Please try again.",
            502,
        ) from None
    except httpx.RequestError as error:
        _log_ollama_error(error)
        raise AIProviderError(
            "AI_PROVIDER_UNAVAILABLE",
            "The local AI could not be reached. Check Ollama and try again.",
            503,
        ) from None

    try:
        data = response.json()
    except ValueError as error:
        _log_ollama_error(error, response.status_code)
        raise AIProviderError(
            "AI_INVALID_RESPONSE",
            "The local AI returned an invalid response. Please try again.",
            502,
        ) from None

    message = data.get("message") if isinstance(data, dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise AIProviderError("AI_EMPTY_RESPONSE", "BayMax could not form a reply. Please try again.", 502)
    return content.strip()


def _generate_gemini(
    settings: Settings,
    *,
    system_prompt: str,
    history: Sequence[ChatMessage],
    user_message: str,
) -> str:
    client = _client(settings)
    contents = [
        types.Content(role=message.role, parts=[types.Part(text=message.content)])
        for message in history
    ]
    contents.append(types.Content(role="user", parts=[types.Part(text=user_message)]))
    response = _with_rate_limit_retry(
        lambda: client.models.generate_content(
            model=settings.gemini_chat_model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                max_output_tokens=1024,
                temperature=0.7,
                response_mime_type="application/json",
                response_schema=RESPONSE_SCHEMA,
            ),
        )
    )
    answer = (response.text or "").strip()
    if not answer:
        raise AIProviderError("AI_EMPTY_RESPONSE", "BayMax could not form a reply. Please try again.", 502)
    return answer


def _log_openai_compatible_error(error: Exception, status: int | None = None) -> None:
    LOGGER.warning(
        "OpenAI-compatible request failed: type=%s status=%s",
        type(error).__name__,
        status,
    )


def _generate_openai_compatible(
    settings: Settings,
    *,
    system_prompt: str,
    history: Sequence[ChatMessage],
    user_message: str,
) -> str:
    if not settings.llm_base_url or not settings.llm_api_key or not settings.llm_model:
        raise AIProviderError(
            "AI_NOT_CONFIGURED",
            "The AI service isn't configured correctly.",
            503,
        )

    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(
        {"role": "assistant" if message.role == "model" else message.role, "content": message.content}
        for message in history
    )
    messages.append({"role": "user", "content": user_message})
    try:
        response = httpx.post(
            f"{settings.llm_base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            json={
                "model": settings.llm_model,
                "messages": messages,
                "temperature": 0.7,
                "max_tokens": 1024,
            },
            timeout=OPENAI_COMPATIBLE_REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as error:
        status = error.response.status_code
        _log_openai_compatible_error(error, status)
        if status == 429:
            raise AIProviderError(
                "AI_RATE_LIMITED",
                "The AI is busy right now. Please try again in a minute.",
                429,
            ) from None
        if status in {401, 403}:
            raise AIProviderError(
                "AI_NOT_CONFIGURED",
                "The AI service isn't configured correctly.",
                status,
            ) from None
        raise AIProviderError(
            "AI_PROVIDER_ERROR",
            "The AI service could not complete this request. Please try again.",
            502,
        ) from None
    except httpx.TimeoutException as error:
        _log_openai_compatible_error(error)
        raise AIProviderError(
            "AI_PROVIDER_TIMEOUT",
            "The AI service is taking longer than expected. Please try again.",
            504,
        ) from None
    except httpx.RequestError as error:
        _log_openai_compatible_error(error)
        raise AIProviderError(
            "AI_PROVIDER_UNAVAILABLE",
            "The AI service could not be reached. Please try again.",
            503,
        ) from None

    try:
        data = response.json()
    except ValueError as error:
        _log_openai_compatible_error(error, response.status_code)
        raise AIProviderError(
            "AI_INVALID_RESPONSE",
            "The AI service returned an invalid response. Please try again.",
            502,
        ) from None

    choices = data.get("choices") if isinstance(data, dict) else None
    choice = choices[0] if isinstance(choices, list) and choices else None
    message = choice.get("message") if isinstance(choice, dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if content is None or (isinstance(content, str) and not content.strip()):
        raise AIProviderError("AI_EMPTY_RESPONSE", "BayMax could not form a reply. Please try again.", 502)
    if not isinstance(content, str):
        raise AIProviderError(
            "AI_INVALID_RESPONSE",
            "The AI service returned an invalid response. Please try again.",
            502,
        )
    return content.strip()


def generate(
    settings: Settings,
    *,
    system_prompt: str,
    history: Sequence[ChatMessage],
    user_message: str,
) -> str:
    if settings.llm_provider == "ollama":
        return _generate_ollama(
            settings,
            system_prompt=system_prompt,
            history=history,
            user_message=user_message,
        )
    if settings.llm_provider == "openai_compatible":
        return _generate_openai_compatible(
            settings,
            system_prompt=system_prompt,
            history=history,
            user_message=user_message,
        )
    return _generate_gemini(
        settings,
        system_prompt=system_prompt,
        history=history,
        user_message=user_message,
    )
