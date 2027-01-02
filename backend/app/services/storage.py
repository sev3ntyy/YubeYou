"""Абстракция хранилища: локальные файлы сейчас, S3/MinIO — позже без правки сервисов."""
from abc import ABC, abstractmethod
from pathlib import Path

from app.config import ROOT_DIR, settings
from app.core.errors import AppError

ALLOWED_EXT = {".mp4", ".webm", ".mov", ".mkv", ".m4v", ".ogg", ".ogv"}


class Storage(ABC):
    """Контракт сохранения медиафайлов."""

    @abstractmethod
    async def save(self, filename: str, content: bytes) -> str:
        """Сохраняет файл и возвращает публичный URL."""

    @abstractmethod
    def resolve(self, url: str) -> Path | None:
        """Преобразует публичный URL обратно в локальный путь (для Range-раздачи)."""


class LocalStorage(Storage):
    """Хранит загрузки в папке uploads/; позже заменяется на MinIOStorage."""

    def __init__(self, base_dir: Path | None = None):
        self.base_dir = base_dir or settings.uploads_path
        self.base_dir.mkdir(parents=True, exist_ok=True)

    async def save(self, filename: str, content: bytes) -> str:
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_EXT:
            ext = ".mp4"
        import uuid
        name = uuid.uuid4().hex + ext
        (self.base_dir / name).write_bytes(content)
        return f"/uploads/{name}"

    def resolve(self, url: str) -> Path | None:
        if not url.startswith("/uploads/"):
            return None
        name = Path(url).name
        path = (self.base_dir / name).resolve()
        if self.base_dir.resolve() not in path.parents:
            return None
        return path if path.is_file() else None


class MinIOStorage(Storage):
    """Заготовка под S3-совместимое хранилище (MinIO).

    Для включения: установить boto3, задать S3_ENDPOINT/S3_BUCKET/S3_KEY/S3_SECRET
    и вернуть этот класс из get_storage(). Сервисы видео менять не нужно.
    """

    async def save(self, filename: str, content: bytes) -> str:
        raise AppError("MinIO ещё не подключён: установите boto3 и настройте конфигурацию", 501, "not_implemented")

    def resolve(self, url: str) -> Path | None:
        return None


_storage: Storage | None = None


def get_storage() -> Storage:
    """Возвращает текущую реализацию хранилища (синглтон)."""
    global _storage
    if _storage is None:
        _storage = LocalStorage()
    return _storage
