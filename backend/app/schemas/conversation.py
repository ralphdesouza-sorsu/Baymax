from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def strip_nonempty_content(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("A message cannot be blank.")
        return normalized


class CitationResponse(BaseModel):
    id: str
    title: str
    snippet: str


class MessageResponse(BaseModel):
    id: str
    role: str
    content: str
    created_at: datetime
    sources: list[CitationResponse]


class ConversationResponse(BaseModel):
    id: str
    title: str
    updated_at: datetime


class ConversationListResponse(BaseModel):
    conversations: list[ConversationResponse]


class ConversationDetailResponse(ConversationResponse):
    messages: list[MessageResponse]


class ChatReplyResponse(BaseModel):
    user_message: MessageResponse
    reply: MessageResponse
