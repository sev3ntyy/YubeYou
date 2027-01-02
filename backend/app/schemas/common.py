"""Общие схемы: пагинация курсором и базовые DTO."""
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class ORMSchema(BaseModel):
    """Базовая схема, умеющая сериализовать SQLAlchemy-объекты."""

    model_config = ConfigDict(from_attributes=True)


class CursorPage(BaseModel, Generic[T]):
    """Страница результатов с курсором для следующего запроса."""

    items: list[T]
    next_cursor: str | None = None
    has_more: bool = False


class MessageOut(BaseModel):
    """Ответ с текстовым статусом."""

    ok: bool = True
    message: str = "Готово"
