"""Абстракция обработки видео: сейчас оригинал как есть, позже FFmpeg/HLS."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ProcessResult:
    """Результат обработки: готовый URL и статус записи."""

    playback_url: str | None
    hls_url: str | None
    status: str
    duration_sec: int = 0


class VideoProcessor(ABC):
    """Контракт видеообработки, не зависящий от конкретной библиотеки."""

    @abstractmethod
    async def process(self, local_path: Path, public_url: str) -> ProcessResult:
        """Подготавливает видео к воспроизведению."""


class PassthroughProcessor(VideoProcessor):
    """Отдаёт оригинальный файл напрямую через <video> + HTTP Range."""

    async def process(self, local_path: Path, public_url: str) -> ProcessResult:
        return ProcessResult(playback_url=public_url, hls_url=None, status="ready")


class FFmpegProcessor(VideoProcessor):
    """Заготовка под транскодирование в HLS через FFmpeg/Celery.

    Для включения: установить ffmpeg, поставить задачу в очередь и записать
    результат в Video.hls_url / Video.status. Сервис видео менять не нужно.
    """

    async def process(self, local_path: Path, public_url: str) -> ProcessResult:
        return ProcessResult(playback_url=public_url, hls_url=None, status="processing")


_processor: VideoProcessor | None = None


def get_processor() -> VideoProcessor:
    """Возвращает текущую реализацию обработчика (синглтон)."""
    global _processor
    if _processor is None:
        _processor = PassthroughProcessor()
    return _processor
