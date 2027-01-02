"""Rate limiting: скользящее окно в памяти.

В продакшне достаточно заменить хранилище на Redis, интерфейс dependency не меняется.
"""
import threading
import time
from typing import Annotated

from fastapi import Depends, Request

from app.core.errors import AppError
from app.core.security import COOKIE_GUEST

_LOCK = threading.Lock()
_BUCKETS: dict[tuple[str, str], list[float]] = {}


def check_rate_limit(key: str, bucket: str, limit: int, window_sec: int) -> None:
    """Проверяет, не превышен ли лимит запросов для заданного ключа."""
    now = time.monotonic()
    full_key = (bucket, key)
    with _LOCK:
        hits = [ts for ts in _BUCKETS.get(full_key, []) if now - ts < window_sec]
        if len(hits) >= limit:
            _BUCKETS[full_key] = hits
            raise AppError("Слишком много запросов, подождите немного", 429, "rate_limited")
        hits.append(now)
        _BUCKETS[full_key] = hits
        # Периодическая очистка старых ключей, чтобы не росла память
        if len(_BUCKETS) > 5000:
            for k, v in list(_BUCKETS.items()):
                if not v or now - v[-1] > window_sec * 2:
                    _BUCKETS.pop(k, None)


def rate_limit(bucket: str, limit: int, window_sec: int):
    """Фабрика FastAPI-зависимостей для ограничения частоты действий."""

    async def dependency(request: Request) -> None:
        key = request.cookies.get(COOKIE_GUEST) or (request.client.host if request.client else "unknown")
        check_rate_limit(key or "unknown", bucket, limit, window_sec)

    return dependency


# Аннотации зависимостей: подставляются в сигнатуры роутеров
UploadRateLimit = Annotated[None, Depends(rate_limit("upload", limit=5, window_sec=60))]
CommentRateLimit = Annotated[None, Depends(rate_limit("comment", limit=20, window_sec=60))]
