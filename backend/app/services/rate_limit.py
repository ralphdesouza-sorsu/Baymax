from math import ceil
from threading import Lock
from time import monotonic

from fastapi import HTTPException, status

CHAT_REQUESTS_PER_MINUTE = 10
CHAT_RATE_WINDOW_SECONDS = 60.0
_rate_windows: dict[str, tuple[float, int]] = {}
_rate_windows_lock = Lock()
_last_cleanup = 0.0


def enforce_chat_rate_limit(user_id: str) -> None:
    now = monotonic()
    global _last_cleanup
    with _rate_windows_lock:
        if now - _last_cleanup >= CHAT_RATE_WINDOW_SECONDS:
            expired_users = [
                uid
                for uid, (window_start, _) in _rate_windows.items()
                if now - window_start >= CHAT_RATE_WINDOW_SECONDS
            ]
            for uid in expired_users:
                _rate_windows.pop(uid, None)
            _last_cleanup = now

        window_start, request_count = _rate_windows.get(user_id, (now, 0))
        if now - window_start >= CHAT_RATE_WINDOW_SECONDS:
            window_start, request_count = now, 0
        if request_count >= CHAT_REQUESTS_PER_MINUTE:
            retry_after = max(1, ceil(window_start + CHAT_RATE_WINDOW_SECONDS - now))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={
                    "code": "CHAT_RATE_LIMITED",
                    "message": "You are sending messages too quickly. Please wait a minute and try again.",
                },
                headers={"Retry-After": str(retry_after)},
            )
        _rate_windows[user_id] = (window_start, request_count + 1)
