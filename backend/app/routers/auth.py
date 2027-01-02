"""Эндпоинты аккаунтов: регистрация, вход, refresh, выход, профиль."""
from fastapi import APIRouter, Request, Response

from app.core.deps import DbSession, OwnerDep, UserDep
from app.core.security import COOKIE_REFRESH, clear_auth_cookies, set_auth_cookies
from app.schemas.auth import AuthOut, LoginIn, RegisterIn, UserOut
from app.schemas.common import MessageOut
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthOut, status_code=201)
async def register(data: RegisterIn, response: Response, db: DbSession):
    """Создаёт пользователя, канал и выдаёт JWT-куки."""
    user, access, refresh = await auth_service.register(
        db, email=str(data.email), username=data.username, password=data.password
    )
    set_auth_cookies(response, access, refresh)
    return AuthOut(user=UserOut.model_validate(user), access_token=access, refresh_token=refresh)


@router.post("/login", response_model=AuthOut)
async def login(data: LoginIn, response: Response, db: DbSession):
    """Вход по логину/email и паролю."""
    user, access, refresh = await auth_service.login(db, login=data.username, password=data.password)
    set_auth_cookies(response, access, refresh)
    return AuthOut(user=UserOut.model_validate(user), access_token=access, refresh_token=refresh)


@router.post("/refresh", response_model=AuthOut)
async def refresh(request: Request, response: Response, db: DbSession):
    """Обновляет access-токен по refresh-куке с ротацией."""
    from app.core.errors import AppError
    from app.core.security import decode_token
    raw = request.cookies.get(COOKIE_REFRESH)
    if not raw:
        raise AppError("Refresh-токен отсутствует", 401, "missing_refresh")
    payload = decode_token(raw, "refresh")
    access, new_refresh = await auth_service.rotate_refresh_token(db, raw, payload)
    set_auth_cookies(response, access, new_refresh)
    user = await auth_service.get_user_out(db, payload["sub"])
    return AuthOut(user=user, access_token=access, refresh_token=new_refresh)


@router.post("/logout", response_model=MessageOut)
async def logout(request: Request, response: Response, db: DbSession):
    """Отзывает refresh-токен и чистит куки."""
    await auth_service.logout(db, request.cookies.get(COOKIE_REFRESH))
    clear_auth_cookies(response)
    return MessageOut(message="Вы вышли из аккаунта")


@router.get("/me", response_model=UserOut | None)
async def me(db: DbSession, owner: OwnerDep):
    """Возвращает текущего пользователя или null для гостя."""
    if not owner.user_id:
        return None
    return await auth_service.get_user_out(db, owner.user_id)


@router.get("/protected-only")
async def protected(user: UserDep):
    """Пример защищённого маршрута для обучения."""
    return {"ok": True, "username": user.username}
