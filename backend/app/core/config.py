from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables."""

    app_name: str = "BayMax API"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    legacy_database_url: str | None = None
    backend_cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080,http://127.0.0.1:8080,https://baymax-licp.vercel.app"
    )
    firebase_project_id: str | None = None
    firebase_service_account_path: str | None = None
    firebase_service_account_json: str | None = None
    llm_provider: Literal["ollama", "openai_compatible", "gemini"] = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"
    ollama_num_ctx: int = Field(default=8192, gt=0)
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    llm_memory_max_characters: int = Field(default=6000, gt=0)
    gemini_api_key: str | None = None
    gemini_chat_model: str = "gemini-3.8-flash"

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        hide_input_in_errors=True,
        extra="ignore",
    )

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.backend_cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
