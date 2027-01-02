"""Базовый репозиторий: только SQL, без бизнес-логики."""
import base64
import json
from typing import Any, Generic, TypeVar

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import SoftDeleteMixin, utcnow

ModelT = TypeVar("ModelT", bound=SoftDeleteMixin)


def encode_cursor(created_at: Any, row_id: str) -> str:
    """Кодирует позицию курсорной пагинации в base64-строку."""
    raw = json.dumps({"ts": created_at.isoformat(), "id": row_id}, ensure_ascii=False)
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii")


def decode_cursor(cursor: str) -> tuple[str, str]:
    """Декодирует курсор; при мусоре отдаёт понятную ошибку."""
    from app.core.errors import AppError
    try:
        data = json.loads(base64.urlsafe_b64decode(cursor.encode("ascii")))
        return str(data["ts"]), str(data["id"])
    except Exception as exc:
        raise AppError("Некорректный курсор пагинации", 400, "invalid_cursor") from exc


class BaseRepository(Generic[ModelT]):
    """Общие операции получения и мягкого удаления."""

    model: type[ModelT]

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get(self, row_id: str) -> ModelT | None:
        """Возвращает живую запись по id (мягко удалённые игнорируются)."""
        stmt = select(self.model).where(self.model.id == row_id, self.model.is_deleted.is_(False))
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def soft_delete(self, obj: ModelT) -> None:
        """Помечает запись удалённой, физически не стирая её."""
        obj.is_deleted = True
        obj.deleted_at = utcnow()
        await self.db.flush()

    @staticmethod
    def apply_cursor(stmt, model, cursor: str | None, descending: bool = True):
        """Добавляет условие (created_at, id) < (>) курсора для keyset-пагинации."""
        if not cursor:
            return stmt
        ts, row_id = decode_cursor(cursor)
        ts_value = datetime_from_iso(ts)
        if descending:
            return stmt.where(or_(
                model.created_at < ts_value,
                (model.created_at == ts_value) & (model.id < row_id),
            ))
        return stmt.where(or_(
            model.created_at > ts_value,
            (model.created_at == ts_value) & (model.id > row_id),
        ))


def datetime_from_iso(value: str):
    """Приводит ISO-строку курсора к naive UTC (так SQLite и PG сравнивают даты одинаково)."""
    from datetime import datetime, timezone
    dt = datetime.fromisoformat(value)
    if dt.tzinfo:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt
