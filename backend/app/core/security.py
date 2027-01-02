"""bcrypt-хеширование паролей, JWT access/refresh и httpOnly-куки."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Request, Response

from app.config import settings
from app.core.errors import AppError

COOKIE_ACCESS = "yy_access"
COOKIE_REFRESH = "yy_refresh"
COOKIE_GUEST = "yy_guest"


def hash_password(password: str) -> str:
    """Хешируем пароль bcrypt с солью (не храним пароль в открытом виде)."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Проверяем пароль против bcrypt-хеша."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def hash_token(token: str) -> str:
    """Хеш refresh-токена для хранения в БД."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_token(user_id: str, username: str, token_type: str) -> str:
    """Создаёт JWT с типом access или refresh и сроком жизни из .env."""
    now = datetime.now(timezone.utc)
    if token_type == "access":
        expire = now + timedelta(minutes=settings.jwt_access_minutes)
    else:
        expire = now + timedelta(days=settings.jwt_refresh_days)
    payload = {
        "sub": user_id,
        "username": username,
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "jti": secrets.token_hex(12),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_token(token: str, expected_type: str) -> dict:
    """Проверяет подпись, срок и тип токена; при ошибке отдаёт 401."""
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.ExpiredSignatureError as exc:
        raise AppError("Срок действия токена истёк", 401, "token_expired") from exc
    except jwt.InvalidTokenError as exc:
        raise AppError("Некорректный токен", 401, "invalid_token") from exc
    if payload.get("type") != expected_type:
        raise AppError("Неверный тип токена", 401, "invalid_token_type")
    return payload


def set_auth_cookies(response: Response, access: str, refresh: str) -> None:
    """Записывает access и refresh в httpOnly-cookie (JS не имеет к ним доступа)."""
    response.set_cookie(
        COOKIE_ACCESS, access, httponly=True, samesite="lax",
        secure=settings.env == "production", max_age=settings.jwt_access_minutes * 60, path="/",
    )
    response.set_cookie(
        COOKIE_REFRESH, refresh, httponly=True, samesite="lax",
        secure=settings.env == "production", max_age=settings.jwt_refresh_days * 86400,
        path="/",
    )


def clear_auth_cookies(response: Response) -> None:
    """Удаляет куки авторизации при выходе."""
    response.delete_cookie(COOKIE_ACCESS, path="/")
    response.delete_cookie(COOKIE_REFRESH, path="/")


def bearer_token(request: Request) -> str | None:
    """Поддерживаем и httpOnly-cookie, и Authorization: Bearer (для API-клиентов)."""
    header = request.headers.get("Authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip()
    return request.cookies.get(COOKIE_ACCESS)
