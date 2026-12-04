import json
from pathlib import Path

import firebase_admin
from google.auth.exceptions import DefaultCredentialsError
from firebase_admin import credentials, firestore
from google.cloud.firestore_v1 import Client as FirestoreClient

from app.core.config import PROJECT_ROOT, Settings, get_settings


class FirebaseConfigurationError(RuntimeError):
    pass


def get_firebase_app(settings: Settings | None = None) -> firebase_admin.App:
    config = settings or get_settings()
    if not config.firebase_project_id:
        raise FirebaseConfigurationError("FIREBASE_PROJECT_ID is not configured.")

    try:
        app = firebase_admin.get_app()
    except ValueError:
        service_account_path = config.firebase_service_account_path
        if service_account_path:
            path = Path(service_account_path)
            if not path.is_absolute():
                path = PROJECT_ROOT / path
            if not path.is_file():
                raise FirebaseConfigurationError("The configured Firebase service account file was not found.") from None
            try:
                credential = credentials.Certificate(str(path))
            except (OSError, ValueError):
                raise FirebaseConfigurationError("The configured Firebase service account file is invalid.") from None
        else:
            try:
                credential = credentials.ApplicationDefault()
            except DefaultCredentialsError:
                raise FirebaseConfigurationError("Configure Firebase service credentials for the backend.") from None
        try:
            app = firebase_admin.initialize_app(
                credential,
                options={"projectId": config.firebase_project_id},
            )
        except ValueError:
            raise FirebaseConfigurationError("Firebase Admin could not initialize for the configured project.") from None

    if app.project_id != config.firebase_project_id:
        raise FirebaseConfigurationError("The initialized Firebase project does not match FIREBASE_PROJECT_ID.")
    return app


def get_firestore_client(settings: Settings | None = None) -> FirestoreClient:
    return firestore.client(app=get_firebase_app(settings))


def verify_firebase_id_token(token: str, settings: Settings | None = None) -> dict[str, object]:
    from firebase_admin import auth

    return auth.verify_id_token(token, app=get_firebase_app(settings), check_revoked=True)


def get_firebase_auth_user_by_email(email: str, settings: Settings | None = None):
    from firebase_admin import auth

    return auth.get_user_by_email(email, app=get_firebase_app(settings))


def get_service_account_payload(settings: Settings | None = None) -> dict[str, object]:
    config = settings or get_settings()
    path_value = config.firebase_service_account_path
    if not path_value:
        raise FirebaseConfigurationError("FIREBASE_SERVICE_ACCOUNT_PATH is required for the PostgreSQL importer.")
    path = Path(path_value)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise FirebaseConfigurationError("The configured Firebase service account file is unreadable or invalid.") from None
    if not isinstance(payload, dict) or payload.get("project_id") != config.firebase_project_id:
        raise FirebaseConfigurationError("The service account project does not match FIREBASE_PROJECT_ID.")
    return payload
