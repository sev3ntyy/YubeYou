"""Общие зависимости: владелец сессии (пользователь или гость) и текущий пользователь."""
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.security import (
    COOKIE_GUEST, COOKIE_REFRESH, bearer_token, clear_auth_cookies,
    decode_token, set_auth_cookies,
)
from app.db.session import get_session


@dataclass
class Owner:
    """Ключ владельца данных: user:<id> для авторизованных, guest:<cookie> для гостей."""

    key: str
    user_id: str | None = None
    username: str | None = None
    is_guest: bool = True


async def get_owner(request: Request, response: Response, db: Annotated[AsyncSession, Depends(get_session)]) -> Owner:
    """Определяет владельца по JWT, при необходимости обновляет access по refresh."""
    token = bearer_token(request)
    if token:
        try:
            payload = decode_token(token, "access")
            return Owner(key=f"user:{payload['sub']}", user_id=payload["sub"],
                         username=payload.get("username"), is_guest=False)
        except AppError:
            # access истёк — пробуем бесшовно обновить по refresh-куке
            refresh = request.cookies.get(COOKIE_REFRESH)
            if refresh:
                try:
                    rp = decode_token(refresh, "refresh")
                    from app.services.auth import rotate_refresh_token
                    access, new_refresh = await rotate_refresh_token(db, refresh, rp)
                    set_auth_cookies(response, access, new_refresh)
                    return Owner(key=f"user:{rp['sub']}", user_id=rp["sub"],
                                 username=rp.get("username"), is_guest=False)
                except AppError:
                    clear_auth_cookies(response)

    guest = request.cookies.get(COOKIE_GUEST)
    if not guest:
        import secrets
        guest = secrets.token_hex(20)
        response.set_cookie(
            COOKIE_GUEST, guest, httponly=True, samesite="lax",
            max_age=31536000, path="/",
        )
    return Owner(key=f"guest:{guest}")


async def require_user(owner: Annotated[Owner, Depends(get_owner)]) -> Owner:
    """Требует авторизации для защищённых эндпоинтов."""
    if owner.is_guest or not owner.user_id:
        raise AppError("Нужно войти в аккаунт", 401, "unauthorized")
    return owner


DbSession = Annotated[AsyncSession, Depends(get_session)]
OwnerDep = Annotated[Owner, Depends(get_owner)]
UserDep = Annotated[Owner, Depends(require_user)]
