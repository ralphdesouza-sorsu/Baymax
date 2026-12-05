from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from firebase_admin.exceptions import FirebaseError
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError
from google.cloud import firestore

from app.api.dependencies import AuthenticatedOwner, get_current_owner
from app.core.config import get_settings
from app.schemas.conversation import (
    ChatReplyResponse,
    CitationResponse,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationResponse,
    MessageCreate,
    MessageResponse,
)
from app.services.ai_provider import AIProviderError
from app.services.conversation import ConversationStoreError, respond_to_message
from app.services.firebase_admin import FirebaseConfigurationError, get_firestore_client
from app.services.memory_cache import MemoryStoreError
from app.services.rate_limit import enforce_chat_rate_limit

router = APIRouter()


def _unavailable_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={"code": "FIREBASE_UNAVAILABLE", "message": "BayMax could not reach your secure conversation store. Please try again."},
    )


def _conversation_response(conversation_id: str, data: dict[str, object]) -> ConversationResponse:
    updated_at = data.get("updatedAt")
    title = data.get("title")
    if not isinstance(updated_at, datetime) or not isinstance(title, str):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"code": "CONVERSATION_DATA_INVALID", "message": "A saved conversation has an invalid shape."},
        )
    return ConversationResponse(id=conversation_id, title=title, updated_at=updated_at)


def _message_sources(data: dict[str, object]) -> list[CitationResponse]:
    sources = data.get("memorySources")
    if not isinstance(sources, list):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"code": "CONVERSATION_DATA_INVALID", "message": "A saved memory citation has an invalid shape."},
        )
    citations: list[CitationResponse] = []
    for source in sources:
        if (
            not isinstance(source, dict)
            or not isinstance(source.get("id"), str)
            or not isinstance(source.get("title"), str)
            or not isinstance(source.get("snippet"), str)
        ):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail={"code": "CONVERSATION_DATA_INVALID", "message": "A saved memory citation has an invalid shape."},
            )
        citations.append(
            CitationResponse(id=source["id"], title=source["title"], snippet=source["snippet"])
        )
    return citations


@router.get("", response_model=ConversationListResponse)
def list_conversations(
    user: AuthenticatedOwner = Depends(get_current_owner),
) -> ConversationListResponse:
    try:
        client = get_firestore_client()
        documents = (
            client.collection("users")
            .document(user.uid)
            .collection("conversations")
            .order_by("updatedAt", direction=firestore.Query.DESCENDING)
            .limit(100)
            .stream()
        )
        conversations = [
            _conversation_response(document.id, document.to_dict() or {})
            for document in documents
        ]
    except (FirebaseConfigurationError, FirebaseError, GoogleAPIError, GoogleAuthError):
        raise _unavailable_error() from None
    return ConversationListResponse(conversations=conversations)


@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
def create_conversation(
    user: AuthenticatedOwner = Depends(get_current_owner),
) -> ConversationResponse:
    try:
        client = get_firestore_client()
        now = datetime.now(timezone.utc)
        reference = client.collection("users").document(user.uid).collection("conversations").document()
        data: dict[str, object] = {"title": "A conversation", "createdAt": now, "updatedAt": now}
        reference.set(data)
    except (FirebaseConfigurationError, FirebaseError, GoogleAPIError, GoogleAuthError):
        raise _unavailable_error() from None
    return _conversation_response(reference.id, data)


@router.get("/{conversation_id}", response_model=ConversationDetailResponse)
def get_conversation(
    conversation_id: str,
    user: AuthenticatedOwner = Depends(get_current_owner),
) -> ConversationDetailResponse:
    try:
        client = get_firestore_client()
        reference = (
            client.collection("users")
            .document(user.uid)
            .collection("conversations")
            .document(conversation_id)
        )
        snapshot = reference.get()
        if not snapshot.exists:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "CONVERSATION_NOT_FOUND", "message": "That conversation could not be found."},
            )
        conversation = _conversation_response(conversation_id, snapshot.to_dict() or {})
        message_documents = list(
            reference.collection("messages")
            .order_by("createdAt", direction=firestore.Query.DESCENDING)
            .limit(200)
            .stream()
        )
        message_documents.reverse()
        messages: list[MessageResponse] = []
        for document in message_documents:
            data = document.to_dict() or {}
            role = data.get("role")
            text = data.get("text")
            created_at = data.get("createdAt")
            if role not in {"user", "model"} or not isinstance(text, str) or not isinstance(created_at, datetime):
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail={"code": "CONVERSATION_DATA_INVALID", "message": "A saved conversation message has an invalid shape."},
                )
            messages.append(
                MessageResponse(
                    id=document.id,
                    role=role,
                    content=text,
                    created_at=created_at,
                    sources=_message_sources(data),
                )
            )
    except (FirebaseConfigurationError, FirebaseError, GoogleAPIError, GoogleAuthError):
        raise _unavailable_error() from None
    return ConversationDetailResponse(**conversation.model_dump(), messages=messages)


@router.post("/{conversation_id}/messages", response_model=ChatReplyResponse)
def send_message(
    conversation_id: str,
    request: MessageCreate,
    user: AuthenticatedOwner = Depends(get_current_owner),
) -> ChatReplyResponse:
    enforce_chat_rate_limit(user.uid)
    try:
        client = get_firestore_client()
        conversation_ref = (
            client.collection("users")
            .document(user.uid)
            .collection("conversations")
            .document(conversation_id)
        )
        if not conversation_ref.get().exists:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "CONVERSATION_NOT_FOUND", "message": "That conversation could not be found."},
            )
        user_message, reply = respond_to_message(
            client,
            get_settings(),
            user.uid,
            conversation_id,
            request.content,
        )
    except AIProviderError as error:
        raise HTTPException(
            status_code=error.status_code,
            detail={"code": error.code, "message": error.message},
        ) from None
    except (FirebaseConfigurationError, FirebaseError, GoogleAPIError, GoogleAuthError):
        raise _unavailable_error() from None
    except MemoryStoreError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"code": "MEMORY_DATA_INVALID", "message": "Saved memory data could not be used."},
        ) from None
    except ConversationStoreError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"code": "CONVERSATION_DATA_INVALID", "message": "Saved conversation data could not be used."},
        ) from None
    return ChatReplyResponse(user_message=user_message, reply=reply)
