from fastapi import APIRouter, Depends, HTTPException, status
from firebase_admin.exceptions import FirebaseError
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError

from app.api.dependencies import AuthenticatedOwner, get_current_owner
from app.core.config import get_settings
from app.core.errors import ErrorResponse
from app.schemas.health import HealthResponse
from app.services.firebase_admin import FirebaseConfigurationError, get_firestore_client
from app.services.health import firestore_is_available

router = APIRouter()


@router.get(
    "/health",
    response_model=HealthResponse,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse}},
)
def get_health(_: AuthenticatedOwner = Depends(get_current_owner)) -> HealthResponse:
    try:
        firestore_is_available(get_firestore_client())
    except (FirebaseConfigurationError, FirebaseError, GoogleAPIError, GoogleAuthError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "FIREBASE_UNAVAILABLE", "message": "Firebase is temporarily unavailable."},
        ) from None
    return HealthResponse(
        status="ok",
        service="baymax-api",
        firestore="connected",
        llm_provider=get_settings().llm_provider,
    )
