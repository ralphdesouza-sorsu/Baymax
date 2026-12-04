from google.cloud.firestore_v1 import Client as FirestoreClient


def firestore_is_available(client: FirestoreClient) -> bool:
    """Return whether Firestore accepts a minimal scoped query."""
    client.collection("users").limit(1).get()
    return True
