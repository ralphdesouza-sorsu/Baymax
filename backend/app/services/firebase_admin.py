import base64
import binascii
import json
from pathlib import Path
from threading import Lock

import firebase_admin
from google.auth.exceptions import DefaultCredentialsError
from firebase_admin import credentials, firestore
from google.cloud.firestore_v1 import Client as FirestoreClient

from app.core.config import PROJECT_ROOT, Settings, get_settings


class FirebaseConfigurationError(RuntimeError):
    pass


_firebase_app_lock = Lock()


def _normalize_service_account_payload(payload: object, config: Settings) -> dict[str, object]:
    if not isinstance(payload, dict) or payload.get("project_id") != config.firebase_project_id:
        raise FirebaseConfigurationError("The service account project does not match FIREBASE_PROJECT_ID.")
    private_key = payload.get("private_key")
    if isinstance(private_key, str):
        payload["private_key"] = private_key.replace("\\n", "\n")
    return payload


def _parse_service_account_json(value: str, config: Settings) -> dict[str, object]:
    raw_value = value.strip()
    try:
        payload = json.loads(raw_value)
    except json.JSONDecodeError:
        compact_value = "".join(raw_value.split())
        padded_value = compact_value + "=" * (-len(compact_value) % 4)
        try:
            decoded = base64.b64decode(padded_value, altchars=b"-_", validate=True).decode("utf-8")
            payload = json.loads(decoded)
        except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError, ValueError):
            raise FirebaseConfigurationError("FIREBASE_SERVICE_ACCOUNT_JSON is invalid.") from None
    return _normalize_service_account_payload(payload, config)


def _read_service_account_payload(config: Settings) -> dict[str, object] | None:
    if config.firebase_service_account_path:
        path = Path(config.firebase_service_account_path)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raise FirebaseConfigurationError("The configured Firebase service account file is unreadable or invalid.") from None
        return _normalize_service_account_payload(payload, config)
    elif config.firebase_service_account_json:
        return _parse_service_account_json(config.firebase_service_account_json, config)
    else:
        return None


def get_firebase_app(settings: Settings | None = None) -> firebase_admin.App:
    config = settings or get_settings()
    if not config.firebase_project_id:
        raise FirebaseConfigurationError("FIREBASE_PROJECT_ID is not configured.")

    with _firebase_app_lock:
        try:
            app = firebase_admin.get_app()
        except ValueError:
            service_account_payload = _read_service_account_payload(config)
            if service_account_payload is not None:
                try:
                    credential = credentials.Certificate(service_account_payload)
                except (TypeError, ValueError):
                    raise FirebaseConfigurationError("The configured Firebase service account is invalid.") from None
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
    payload = _read_service_account_payload(config)
    if payload is None:
        raise FirebaseConfigurationError("Configure Firebase service credentials for the backend.")
    return payload
