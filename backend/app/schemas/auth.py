"""Схемы регистрации, входа и профиля."""
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMSchema


class RegisterIn(BaseModel):
    """Данные для создания аккаунта."""

    email: EmailStr
    username: str = Field(min_length=3, max_length=24)
    password: str = Field(min_length=6, max_length=128)


class LoginIn(BaseModel):
    """Вход по логину или email и паролю."""

    username: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class UserOut(ORMSchema):
    """Публичный профиль пользователя (без хеша пароля)."""

    id: str
    email: str
    username: str
    avatar_url: str | None = None
    is_verified: bool = False
    created_at: datetime


class AuthOut(BaseModel):
    """Ответ на вход/регистрацию: токены отдаются в куках, но доступны и в JSON."""

    user: UserOut
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
