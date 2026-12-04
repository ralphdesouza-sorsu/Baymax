from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from firebase_admin.exceptions import FirebaseError
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError
from google.cloud import firestore

from app.api.dependencies import AuthenticatedOwner, get_current_owner
from app.schemas.memory import MemoryCreate, MemoryResponse, MemoryUpdate
from app.services.firebase_admin import FirebaseConfigurationError, get_firestore_client
from app.services.memory_cache import invalidate_user_memories_cache

router = APIRouter()


def _unavailable_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={"code": "FIREBASE_UNAVAILABLE", "message": "BayMax could not reach your secure memory store. Please try again."},
    )


def _response(memory_id: str, data: dict[str, object]) -> MemoryResponse:
    created_at = data.get("createdAt")
    updated_at = data.get("updatedAt")
    event_date = data.get("date")
    if (
        not isinstance(data.get("title"), str)
        or not isinstance(data.get("text"), str)
        or not isinstance(data.get("category"), str)
        or (event_date is not None and not isinstance(event_date, str))
        or not isinstance(created_at, datetime)
        or not isinstance(updated_at, datetime)
    ):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"code": "MEMORY_DATA_INVALID", "message": "A saved memory has an invalid shape."},
        )
    return MemoryResponse(
        id=memory_id,
        title=data["title"],
        text=data["text"],
        category=data["category"],
        event_date=event_date,
        created_at=created_at,
        updated_at=updated_at,
    )


@router.post("", response_model=MemoryResponse, status_code=status.HTTP_201_CREATED)
def create_memory(
    request: MemoryCreate,
    user: AuthenticatedOwner = Depends(get_current_owner),
) -> MemoryResponse:
    try:
        client = get_firestore_client()
        now = datetime.now(timezone.utc)
        reference = client.collection("users").document(user.uid).collection("memories").document()
        data: dict[str, object] = {
            "title": request.title,
            "text": request.text,
            "category": request.category,
            "date": request.event_date.isoformat() if request.event_date else None,
            "createdAt": now,
            "updatedAt": now,
            "versionNumber": 1,
        }
        batch = client.batch()
        batch.set(reference, data)
        batch.set(
            reference.collection("versions").document("v00000001"),
            {
                "versionNumber": 1,
                "title": request.title,
                "text": request.text,
                "category": request.category,
                "date": data["date"],
                "createdAt": now,
            },
        )
        batch.commit()
        invalidate_user_memories_cache(user.uid)
    except (FirebaseConfigurationError, FirebaseError, GoogleAPIError, GoogleAuthError):
        raise _unavailable_error() from None
    return _response(reference.id, data)


@router.patch("/{memory_id}", response_model=MemoryResponse)
def update_memory(
    memory_id: str,
    request: MemoryUpdate,
    user: AuthenticatedOwner = Depends(get_current_owner),
) -> MemoryResponse:
    try:
        client = get_firestore_client()
        reference = client.collection("users").document(user.uid).collection("memories").document(memory_id)

        @firestore.transactional
        def append_version(transaction):
            snapshot = reference.get(transaction=transaction)
            if not snapshot.exists:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail={"code": "MEMORY_NOT_FOUND", "message": "That memory could not be found."},
                )
            data = snapshot.to_dict() or {}
            current_version = data.get("versionNumber")
            if not isinstance(current_version, int) or current_version < 1:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail={"code": "MEMORY_DATA_INVALID", "message": "A saved memory has an invalid version."},
                )
            version_number = current_version + 1
            now = datetime.now(timezone.utc)
            event_date = request.event_date.isoformat() if request.event_date else None
            changes: dict[str, object] = {
                "title": request.title,
                "text": request.text,
                "category": request.category,
                "date": event_date,
                "updatedAt": now,
                "versionNumber": version_number,
            }
            transaction.update(reference, changes)
            transaction.create(
                reference.collection("versions").document(f"v{version_number:08d}"),
                {
                    "versionNumber": version_number,
                    "title": request.title,
                    "text": request.text,
                    "category": request.category,
                    "date": event_date,
                    "createdAt": now,
                },
            )
            data.update(changes)
            return data

        data = append_version(client.transaction())
        invalidate_user_memories_cache(user.uid)
    except (FirebaseConfigurationError, FirebaseError, GoogleAPIError, GoogleAuthError):
        raise _unavailable_error() from None
    return _response(memory_id, data)


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_memory(
    memory_id: str,
    user: AuthenticatedOwner = Depends(get_current_owner),
) -> Response:
    try:
        client = get_firestore_client()
        reference = client.collection("users").document(user.uid).collection("memories").document(memory_id)
        if not reference.get().exists:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "MEMORY_NOT_FOUND", "message": "That memory could not be found."},
            )
        versions = list(reference.collection("versions").stream())
        for offset in range(0, len(versions), 450):
            batch = client.batch()
            for version in versions[offset : offset + 450]:
                batch.delete(version.reference)
            batch.commit()
        reference.delete()
        invalidate_user_memories_cache(user.uid)
    except (FirebaseConfigurationError, FirebaseError, GoogleAPIError, GoogleAuthError):
        raise _unavailable_error() from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
