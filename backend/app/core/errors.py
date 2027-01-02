"""Единый обработчик ошибок для всего приложения."""
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class AppError(Exception):
    """Доменная ошибка с HTTP-статусом и машинным кодом."""

    def __init__(self, message: str, status_code: int = 400, code: str = "bad_request"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


def _payload(request: Request, code: str, message: str) -> dict:
    """Старый SPA ожидает {"error": "строка"}, новый REST — структурированный объект."""
    if request.url.path.startswith("/api/v1/"):
        return {"error": {"code": code, "message": message}}
    return {"error": message}


def register_error_handlers(app: FastAPI) -> None:
    """Подключает обработчики всех типов ошибок к приложению."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError):
        return JSONResponse(_payload(request, exc.code, exc.message), status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        msg = f"Некорректные данные: {first.get('loc', ['?'])[-1]} — {first.get('msg', 'ошибка')}"
        return JSONResponse(_payload(request, "validation_error", msg), status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http(request: Request, exc: StarletteHTTPException):
        messages = {401: "Требуется авторизация", 403: "Доступ запрещён", 404: "Не найдено", 429: "Слишком много запросов"}
        return JSONResponse(
            _payload(request, f"http_{exc.status_code}", str(exc.detail) or messages.get(exc.status_code, "Ошибка")),
            status_code=exc.status_code,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception):
        # В реальном продакшне сюда подключают Sentry / структурированный лог
        return JSONResponse(_payload(request, "internal_error", "Внутренняя ошибка сервера"), status_code=500)
