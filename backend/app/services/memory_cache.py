import time
from dataclasses import dataclass
from threading import Lock

from google.cloud import firestore
from google.cloud.firestore_v1 import Client as FirestoreClient

MEMORY_CACHE_SECONDS = 30
MAX_PROMPT_MEMORIES = 30
MAX_PROMPT_CHARACTERS = 12000


@dataclass(frozen=True)
class PromptMemory:
    id: str
    title: str
    text: str
    category: str
    date: str | None


_memory_cache: dict[str, tuple[float, tuple[PromptMemory, ...]]] = {}
_cache_generation: dict[str, int] = {}
_memory_cache_lock = Lock()


class MemoryStoreError(RuntimeError):
    pass


def get_memories_for_prompt(client: FirestoreClient, owner_uid: str) -> list[PromptMemory]:
    while True:
        with _memory_cache_lock:
            cached = _memory_cache.get(owner_uid)
            if cached and cached[0] > time.monotonic():
                return list(cached[1])
            generation = _cache_generation.get(owner_uid, 0)

        documents = (
            client.collection("users")
            .document(owner_uid)
            .collection("memories")
            .order_by("createdAt", direction=firestore.Query.DESCENDING)
            .limit(MAX_PROMPT_MEMORIES)
            .stream()
        )
        memories: list[PromptMemory] = []
        characters_remaining = MAX_PROMPT_CHARACTERS
        for document in documents:
            data = document.to_dict() or {}
            title = data.get("title")
            text = data.get("text")
            category = data.get("category")
            event_date = data.get("date")
            if (
                not isinstance(title, str)
                or not isinstance(text, str)
                or not isinstance(category, str)
                or (event_date is not None and not isinstance(event_date, str))
            ):
                raise MemoryStoreError("A saved memory has an invalid shape.")

            overhead = len(title) + len(category) + len(event_date or "") + 32
            available_text = characters_remaining - overhead
            if available_text <= 0:
                break
            excerpt = text[:available_text]
            memories.append(
                PromptMemory(
                    id=document.id,
                    title=title,
                    text=excerpt,
                    category=category,
                    date=event_date,
                )
            )
            characters_remaining -= overhead + len(excerpt)
            if len(excerpt) < len(text):
                break

        result = tuple(memories)
        with _memory_cache_lock:
            if generation != _cache_generation.get(owner_uid, 0):
                continue
            _memory_cache[owner_uid] = (time.monotonic() + MEMORY_CACHE_SECONDS, result)
            return list(result)


def fit_memories_to_character_budget(
    memories: list[PromptMemory],
    max_characters: int,
) -> list[PromptMemory]:
    fitted: list[PromptMemory] = []
    characters_remaining = max(0, max_characters)
    for memory in memories:
        overhead = len(memory.id) + len(memory.title) + len(memory.category) + len(memory.date or "") + 64
        available_text = characters_remaining - overhead
        if available_text <= 0:
            break
        excerpt = memory.text[:available_text]
        fitted.append(
            PromptMemory(
                id=memory.id,
                title=memory.title,
                text=excerpt,
                category=memory.category,
                date=memory.date,
            )
        )
        characters_remaining -= overhead + len(excerpt)
        if len(excerpt) < len(memory.text):
            break
    return fitted


def invalidate_user_memories_cache(owner_uid: str) -> None:
    with _memory_cache_lock:
        _cache_generation[owner_uid] = _cache_generation.get(owner_uid, 0) + 1
        _memory_cache.pop(owner_uid, None)


def clear_memory_cache() -> None:
    with _memory_cache_lock:
        _memory_cache.clear()
        _cache_generation.clear()
