from fastapi import APIRouter

from app.api.routes.conversations import router as conversations_router
from app.api.routes.health import router as health_router
from app.api.routes.memories import router as memories_router

api_router = APIRouter()
api_router.include_router(health_router, tags=["health"])
api_router.include_router(memories_router, prefix="/memories", tags=["memories"])
api_router.include_router(conversations_router, prefix="/conversations", tags=["conversations"])
