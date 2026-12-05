from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.router import api_router
from app.core.config import get_settings

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.get("/health", tags=["health"])
def public_health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/__debug", include_in_schema=False)
def debug_request_paths(request: Request) -> dict[str, object]:
    route_paths = {
        route.path
        for route in app.routes
        if isinstance(getattr(route, "path", None), str)
    }
    route_paths.update(app.openapi()["paths"])
    return {
        "path": request.scope["path"],
        "root_path": request.scope.get("root_path", ""),
        "route_paths": sorted(route_paths),
    }


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(_, exc: StarletteHTTPException) -> JSONResponse:
    if isinstance(exc.detail, dict) and {"code", "message"}.issubset(exc.detail):
        content = exc.detail
    else:
        content = {"code": "HTTP_ERROR", "message": str(exc.detail)}
    return JSONResponse(status_code=exc.status_code, content=content, headers=exc.headers)


app.include_router(api_router, prefix=settings.api_v1_prefix)
