"""Агрегатор всех роутеров приложения."""
from fastapi import APIRouter

from app.routers import analytics, auth, comments, compat, social, videos

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(videos.router)
api_router.include_router(comments.router)

# social и analytics уже объявляют префикс /api/v1 внутри собственных роутеров
root_router = APIRouter()
root_router.include_router(social.router)
root_router.include_router(analytics.router)
root_router.include_router(compat.router)
