from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    firestore: Literal["connected"]
    llm_provider: Literal["ollama", "openai_compatible", "gemini"]
