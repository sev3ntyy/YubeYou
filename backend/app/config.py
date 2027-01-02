"""Настройки приложения: читаются из .env через pydantic-settings."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Единый источник секретов и конфигурации."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "YubeYou"
    env: str = "development"
    # Относительные пути в .env resolves относительно backend/
    database_url: str = "sqlite+aiosqlite:///../data/yubeyou_fastapi.db"
    jwt_secret: str = "dev-only-secret-change-me-in-env"
    jwt_access_minutes: int = 15
    jwt_refresh_days: int = 30
    upload_dir: str = "../uploads"
    max_upload_mb: int = 200
    ffmpeg_enabled: bool = False

    @property
    def uploads_path(self) -> Path:
        """Абсолютный путь к папке загруженных файлов."""
        p = Path(self.upload_dir)
        return p if p.is_absolute() else (BACKEND_DIR / p).resolve()

    @property
    def db_path_or_url(self) -> str:
        """Абсолютный SQLite URL (для Alembic) или исходный PostgreSQL URL."""
        if not self.database_url.startswith("sqlite"):
            return self.database_url
        rel = self.database_url.split("///", 1)[1]
        p = Path(rel)
        if not p.is_absolute():
            p = (BACKEND_DIR / p).resolve()
        return f"sqlite+aiosqlite:///{p.as_posix()}"


@lru_cache
def get_settings() -> Settings:
    """Кэшируем настройки на время жизни процесса."""
    return Settings()


settings = get_settings()
