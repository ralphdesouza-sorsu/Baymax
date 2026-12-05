from importlib import import_module
import sys
from urllib.parse import quote, unquote_plus

from starlette.types import ASGIApp, Receive, Scope, Send

sys.dont_write_bytecode = True

ORIGINAL_PATH_QUERY_PARAMETER = "__baymax_original_path"


class VercelPathAdapter:
    def __init__(self, application: ASGIApp) -> None:
        self.application = application

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            query_parts = scope.get("query_string", b"").split(b"&")
            original_path: str | None = None
            remaining_query_parts: list[bytes] = []
            for part in query_parts:
                key, _, value = part.partition(b"=")
                if unquote_plus(key.decode("latin-1")) == ORIGINAL_PATH_QUERY_PARAMETER:
                    original_path = unquote_plus(value.decode("latin-1"))
                else:
                    remaining_query_parts.append(part)

            if original_path is not None and original_path.startswith("/"):
                scope = {
                    **scope,
                    "path": original_path,
                    "raw_path": quote(original_path, safe="/").encode("ascii"),
                    "query_string": b"&".join(remaining_query_parts),
                }

        await self.application(scope, receive, send)


app = VercelPathAdapter(import_module("app.main").app)

__all__ = ["app"]
