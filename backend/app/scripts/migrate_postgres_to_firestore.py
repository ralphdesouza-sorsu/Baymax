import argparse
from collections.abc import Iterable
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import UUID

from firebase_admin import auth
from firebase_admin.exceptions import FirebaseError
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError
from google.cloud.firestore_v1 import Client as FirestoreClient
from sqlalchemy import create_engine, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.conversation import Conversation, Message, MessageCitation
from app.models.memory import Memory, MemoryVersion
from app.models.owner_profile import OwnerProfile
from app.models.user import User
from app.services.firebase_admin import (
    FirebaseConfigurationError,
    get_firebase_app,
    get_firebase_auth_user_by_email,
    get_firestore_client,
)

BATCH_SIZE = 450
MAX_MIGRATED_CITATIONS = 6


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _commit_writes(client: FirestoreClient, writes: Iterable[tuple[object, dict[str, object]]]) -> int:
    batch = client.batch()
    pending = 0
    total = 0
    for reference, data in writes:
        batch.set(reference, data, merge=True)
        pending += 1
        total += 1
        if pending == BATCH_SIZE:
            batch.commit()
            batch = client.batch()
            pending = 0
    if pending:
        batch.commit()
    return total


def migrate(settings: Settings, *, apply_changes: bool) -> dict[str, int]:
    if not settings.legacy_database_url:
        raise RuntimeError("LEGACY_DATABASE_URL must be set to read the PostgreSQL source.")
    get_firebase_app(settings)
    client = get_firestore_client(settings)
    engine = create_engine(settings.legacy_database_url, pool_pre_ping=True, connect_args={"connect_timeout": 5})
    counts = {"owners_mapped": 0, "owners_skipped": 0, "memories": 0, "conversations": 0, "messages": 0}
    writes: list[tuple[object, dict[str, object]]] = []

    try:
        with Session(engine) as session:
            owners = session.scalars(
                select(User).where(User.role == "OWNER", User.status == "ACTIVE")
            ).all()
            for owner in owners:
                try:
                    firebase_user = get_firebase_auth_user_by_email(owner.email.lower(), settings)
                except auth.UserNotFoundError:
                    counts["owners_skipped"] += 1
                    continue
                if firebase_user.disabled:
                    counts["owners_skipped"] += 1
                    continue
                counts["owners_mapped"] += 1
                owner_uid = firebase_user.uid
                user_reference = client.collection("users").document(owner_uid)
                profile = session.get(OwnerProfile, owner.id)
                display_name = profile.display_name if profile else owner.email.split("@", 1)[0]
                writes.append(
                    (
                        user_reference,
                        {
                            "email": firebase_user.email or owner.email.lower(),
                            "displayName": display_name,
                            "createdAt": _utc(owner.created_at),
                        },
                    )
                )

                memories = session.scalars(select(Memory).where(Memory.owner_id == owner.id)).all()
                for memory in memories:
                    memory_reference = user_reference.collection("memories").document(str(memory.id))
                    versions = session.scalars(
                        select(MemoryVersion)
                        .where(MemoryVersion.memory_id == memory.id)
                        .order_by(MemoryVersion.version_number)
                    ).all()
                    if not versions:
                        versions = [
                            SimpleNamespace(
                                version_number=1,
                                title=memory.title,
                                text=memory.text,
                                category=memory.category,
                                event_date=memory.event_date,
                                created_at=memory.updated_at,
                            )
                        ]
                    writes.append(
                        (
                            memory_reference,
                            {
                                "title": memory.title,
                                "text": memory.text,
                                "category": memory.category,
                                "date": memory.event_date.isoformat() if memory.event_date else None,
                                "createdAt": _utc(memory.created_at),
                                "updatedAt": _utc(memory.updated_at),
                                "versionNumber": max(version.version_number for version in versions),
                            },
                        )
                    )
                    for version in versions:
                        writes.append(
                            (
                                memory_reference.collection("versions").document(
                                    f"v{version.version_number:08d}"
                                ),
                                {
                                    "versionNumber": version.version_number,
                                    "title": version.title,
                                    "text": version.text,
                                    "category": version.category,
                                    "date": version.event_date.isoformat() if version.event_date else None,
                                    "createdAt": _utc(version.created_at),
                                },
                            )
                        )
                    counts["memories"] += 1

                conversations = session.scalars(
                    select(Conversation).where(Conversation.owner_id == owner.id)
                ).all()
                for conversation in conversations:
                    conversation_reference = user_reference.collection("conversations").document(str(conversation.id))
                    writes.append(
                        (
                            conversation_reference,
                            {
                                "title": conversation.title,
                                "createdAt": _utc(conversation.created_at),
                                "updatedAt": _utc(conversation.updated_at),
                            },
                        )
                    )
                    messages = session.scalars(
                        select(Message)
                        .where(Message.conversation_id == conversation.id)
                        .order_by(Message.created_at, Message.id)
                    ).all()
                    citation_map: dict[UUID, list[dict[str, str]]] = {}
                    if messages:
                        citation_rows = session.execute(
                            select(
                                MessageCitation.message_id,
                                Memory.id,
                                MemoryVersion.title,
                                MessageCitation.snippet,
                            )
                            .join(Memory, Memory.id == MessageCitation.memory_id)
                            .join(
                                MemoryVersion,
                                (MemoryVersion.id == MessageCitation.version_id)
                                & (MemoryVersion.memory_id == Memory.id),
                            )
                            .where(
                                MessageCitation.message_id.in_([message.id for message in messages]),
                                Memory.owner_id == owner.id,
                            )
                        ).all()
                        for message_id, memory_id, title, snippet in citation_rows:
                            citation_map.setdefault(message_id, []).append(
                                {"id": str(memory_id), "title": title, "snippet": snippet}
                            )

                    for message in messages:
                        sources = citation_map.get(message.id, [])[:MAX_MIGRATED_CITATIONS]
                        message_reference = conversation_reference.collection("messages").document(str(message.id))
                        writes.append(
                            (
                                message_reference,
                                {
                                    "role": message.role,
                                    "text": message.content,
                                    "createdAt": _utc(message.created_at),
                                    "memoryIdsUsed": [source["id"] for source in sources],
                                    "memorySources": sources,
                                },
                            )
                        )
                        counts["messages"] += 1
                    counts["conversations"] += 1

        if apply_changes:
            counts["documents_written"] = _commit_writes(client, writes)
        else:
            counts["documents_planned"] = len(writes)
    finally:
        engine.dispose()
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Migrate BayMax PostgreSQL records to Firebase Firestore.")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write the migration. Without this option, only report the planned changes.",
    )
    args = parser.parse_args()
    try:
        counts = migrate(get_settings(), apply_changes=args.apply)
    except FirebaseConfigurationError as error:
        raise SystemExit(f"Migration configuration error: {error}") from None
    except RuntimeError as error:
        raise SystemExit(str(error)) from None
    except (FirebaseError, GoogleAPIError, GoogleAuthError, OSError, SQLAlchemyError):
        raise SystemExit("Migration could not access Firebase or the legacy database. Check configuration and connectivity.") from None

    mode = "APPLIED" if args.apply else "DRY RUN"
    print(f"{mode}: mapped owners={counts['owners_mapped']}, skipped owners={counts['owners_skipped']}, "
          f"memories={counts['memories']}, conversations={counts['conversations']}, messages={counts['messages']}.")
    if not args.apply:
        print(f"Planned Firestore writes: {counts['documents_planned']}. Review the counts, then rerun with --apply.")
    else:
        print(f"Firestore documents written: {counts['documents_written']}.")


if __name__ == "__main__":
    main()
