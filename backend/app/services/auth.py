"""Сервис авторизации: bcrypt, JWT access/refresh, ротация токенов."""
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.errors import AppError
from app.core.security import create_token, hash_password, hash_token, verify_password
from app.models.user import User
from app.repositories.channels import ChannelRepository
from app.repositories.users import RefreshTokenRepository, UserRepository
from app.schemas.auth import UserOut


async def create_token_pair(db: AsyncSession, user: User) -> tuple[str, str]:
    """Создаёт access + refresh и записывает refresh-хеш в таблицу."""
    access = create_token(user.id, user.username, "access")
    refresh = create_token(user.id, user.username, "refresh")
    expires_at = datetime.now(timezone.utc) + timedelta(days=settings.jwt_refresh_days)
    await RefreshTokenRepository(db).create(
        user_id=user.id, token_hash=hash_token(refresh), expires_at=expires_at
    )
    await db.commit()
    return access, refresh


async def register(db: AsyncSession, *, email: str, username: str, password: str) -> tuple[User, str, str]:
    """Регистрирует пользователя и автоматически создаёт ему канал."""
    repo = UserRepository(db)
    if await repo.exists_email(email):
        raise AppError("Этот email уже занят", 409, "email_taken")
    if await repo.exists_username(username):
        raise AppError("Этот логин уже занят", 409, "username_taken")
    user = await repo.create(email=email, username=username, password_hash=hash_password(password))
    await ChannelRepository(db).create(
        owner_id=user.id, name=username, handle="@" + username.lower(),
        description="Новый канал на YubeYou",
    )
    access, refresh = await create_token_pair(db, user)
    return user, access, refresh


async def login(db: AsyncSession, *, login: str, password: str) -> tuple[User, str, str]:
    """Проверяет пароль bcrypt и выдаёт токены."""
    user = await UserRepository(db).find_by_login(login)
    if not user or not verify_password(password, user.password_hash):
        raise AppError("Неверный логин или пароль", 401, "invalid_credentials")
    access, refresh = await create_token_pair(db, user)
    return user, access, refresh


async def rotate_refresh_token(db: AsyncSession, raw_refresh: str, payload: dict) -> tuple[str, str]:
    """Отзывает старый refresh и выдаёт новую пару (ротация)."""
    tokens = RefreshTokenRepository(db)
    row = await tokens.find_active(hash_token(raw_refresh))
    if not row or row.user_id != payload.get("sub"):
        raise AppError("Refresh-токен не найден или отозван", 401, "invalid_refresh")
    user = await UserRepository(db).get(row.user_id)
    if not user:
        raise AppError("Пользователь не найден", 401, "invalid_refresh")
    await tokens.revoke(row)
    access, refresh = await create_token_pair(db, user)
    return access, refresh


async def logout(db: AsyncSession, raw_refresh: str | None) -> None:
    """Отзывает refresh-токен при выходе."""
    if not raw_refresh:
        return
    row = await RefreshTokenRepository(db).find_active(hash_token(raw_refresh))
    if row:
        await RefreshTokenRepository(db).revoke(row)
        await db.commit()


async def get_user_out(db: AsyncSession, user_id: str) -> UserOut:
    """Возвращает публичный профиль по id."""
    user = await UserRepository(db).get(user_id)
    if not user:
        raise AppError("Пользователь не найден", 404, "user_not_found")
    return UserOut.model_validate(user)
