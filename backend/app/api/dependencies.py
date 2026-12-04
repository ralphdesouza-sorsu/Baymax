from dataclasses import dataclass

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from google.auth.exceptions import GoogleAuthError
from firebase_admin import auth
from firebase_admin.exceptions import FirebaseError

from app.core.config import get_settings
from app.services.firebase_admin import FirebaseConfigurationError, verify_firebase_id_token

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedOwner:
    uid: str
    email: str
    display_name: str


def get_current_owner(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthenticatedOwner:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "AUTH_REQUIRED", "message": "Please sign in to continue."},
        )
    try:
        claims = verify_firebase_id_token(credentials.credentials, get_settings())
    except (auth.InvalidIdTokenError, auth.ExpiredIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_TOKEN", "message": "Please sign in again."},
        ) from None
    except (FirebaseConfigurationError, FirebaseError, GoogleAuthError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "FIREBASE_UNAVAILABLE", "message": "Secure sign-in is temporarily unavailable."},
        ) from None

    uid = claims.get("uid")
    if not isinstance(uid, str) or not uid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_TOKEN", "message": "Please sign in again."},
        )
    email = claims.get("email")
    display_name = claims.get("name")
    return AuthenticatedOwner(
        uid=uid,
        email=email if isinstance(email, str) else "",
        display_name=display_name if isinstance(display_name, str) else "",
    )
