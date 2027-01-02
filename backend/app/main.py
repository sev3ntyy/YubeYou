"""Точка входа FastAPI-приложения YubeYou."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from starlette.staticfiles import StaticFiles

from app.config import ROOT_DIR, settings
from app.core.errors import register_error_handlers
from app.db.session import SessionLocal
from app.routers import api_router, root_router
from app.services.seed_data import ensure_seeded
from app.services.storage import get_storage


@asynccontextmanager
async def lifespan(app: FastAPI):
    """При первом запуске наполняем пустую БД демо-каталогом."""
    async with SessionLocal() as db:
        await ensure_seeded(db)
    yield


app = FastAPI(
    title=settings.app_name,
    description="Асинхронный видеохостинг: routers → services → repositories → models",
    version="1.0.0",
    lifespan=lifespan,
)

register_error_handlers(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8000", "http://127.0.0.1:8000",
                   "http://localhost:8001", "http://127.0.0.1:8001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
app.include_router(root_router)


@app.get("/health")
async def health():
    """Простая проверка, что сервер жив."""
    return {"status": "ok", "app": settings.app_name, "env": settings.env}


@app.get("/uploads/{filename:path}")
async def serve_upload(filename: str, request: Request):
    """Раздача загруженных файлов с поддержкой HTTP Range (перемотка видео)."""
    from app.core.errors import AppError
    storage = get_storage()
    path = storage.resolve("/uploads/" + Path(filename).name)
    if not path:
        raise AppError("Файл не найден", 404, "file_not_found")
    return FileResponse(path)


# Раздача существующего SPA (пока не готов отдельный React-фронтенд)
app.mount("/js", StaticFiles(directory=ROOT_DIR / "js"), name="js")
app.mount("/data", StaticFiles(directory=ROOT_DIR / "data"), name="data")


@app.get("/styles.css")
async def styles():
    return FileResponse(ROOT_DIR / "styles.css", media_type="text/css")


@app.get("/")
async def index():
    return FileResponse(ROOT_DIR / "index.html", media_type="text/html")
