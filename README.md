# YubeYou — видеохостинг в фиолетовом градиенте

Рабочий прототип YouTube-подобной платформы с **асинхронным FastAPI-бэкендом** и текущим SPA-интерфейсом. Всё бесплатно: без карт, без платных тарифов, без внешних API и обязательных сервисов (SQLite + локальные файлы). Интерфейс открывается и как статический сайт на GitHub Pages.

> Проект задуман для обучения: слоистая архитектура `routers → services → repositories → models`, миграции Alembic, Pydantic v2, JWT в httpOnly-куках, единый обработчик ошибок и rate limiting. Точки расширения (`Storage`, `VideoProcessor`) позволяют позже перейти на PostgreSQL, MinIO и FFmpeg/HLS без переписывания всей логики.

## Запуск локально

### Основной вариант — FastAPI

```powershell
cd backend
py -m pip install -r requirements.txt
py -m alembic upgrade head
py -m uvicorn app.main:app --reload --port 8001
```

Откройте **http://localhost:8001** (интерактивная документация API: `/docs`).

При первом запуске пустая БД автоматически наполняется демо-каталогом из `data/seed.json` (8 каналов, 28 видео, 79 комментариев). Файл `.env` создаётся из `backend/.env.example`; в нём можно задать `JWT_SECRET`, `DATABASE_URL`, `UPLOAD_DIR`, `MAX_UPLOAD_MB`, `FFMPEG_ENABLED`.

### Запасной вариант — один файл без зависимостей

```powershell
py server.py
```

Откройте **http://localhost:8000**. Старый сервер на стандартной библиотеке оставлен как резерв и для сравнения с новой архитектурой.

### Статический режим

Откройте `index.html` напрямую или **https://sev3ntyy.github.io/YubeYou/**: приложение работает в офлайн-режиме и хранит подписки, лайки, комментарии и доход в `localStorage`. Загрузка видеофайлов на сервер в этом режиме недоступна.

## Что уже работает

- **Главная**: рекомендации, категории, «Продолжить просмотр», обложки в фиолетовом градиенте с превью при наведении
- **Плеер**: анимированный демо-плеер для каталога + настоящий HTML5 `<video>` с HTTP Range для загруженных файлов; перемотка, скорость, звук, широкий экран, fullscreen, автопереход
- **Реклама и доход**: пре-ролл перед видео, пропуск через 3 секунды, каждый показ приносит деньги в Студию (симуляция RPM)
- **Шортсы**: вертикальная лента, переключение стрелками ↑↓, колёсиком и кнопками
- **Поиск**: подсказки по мере ввода, категории, сортировка
- **Социальное**: лайки/дизлайки, подписки, комментарии с ответами, «Позже», история, страницы каналов
- **Загрузка**: drag & drop видео (MP4/WebM/MOV до 200 МБ), авто-палитра из кадра, обычное видео или Шортс
- **Студия создателя**: доход, рекламные показы, просмотры, подписчики, график, настройки рекламы и RPM, список своих видео, экспорт CSV
- **Аккаунты**: регистрация/вход (bcrypt + JWT access/refresh в httpOnly-куках), гостевой режим работает сразу
- **Тёмная и светлая темы**, адаптивная вёрстка, уведомления

## Архитектура FastAPI

```text
backend/
├── alembic.ini                # настройки миграций
├── migrations/                # версии схемы БД (alembic upgrade head)
├── requirements.txt           # зависимости
├── .env.example               # шаблон переменных окружения
└── app/
    ├── main.py                # создание приложения, lifespan, раздача SPA
    ├── config.py              # Settings (pydantic-settings)
    ├── db/
    │   ├── base.py            # Base, миксины id/created_at/updated_at/soft delete
    │   └── session.py         # async engine, AsyncSession, get_session
    ├── models/                # 14 SQLAlchemy 2.0 таблиц
    ├── schemas/               # Pydantic v2: вход/выход API
    ├── repositories/          # только SQL, без бизнес-логики
    ├── services/              # бизнес-логика, файлы, аналитика, сид
    ├── core/                  # ошибки, JWT/bcrypt, зависимости, rate limit
    └── routers/               # HTTP-слой: /api/v1/* + совместимость с SPA
```

Поток запроса: `router → зависимость (Owner/Db) → service → repository → БД`. Ошибки поднимаются как `AppError` и превращаются в единый JSON-ответ обработчиком в `core/errors.py`.

### API

- **Чистый REST** (`/api/v1`): `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`, `/auth/me`, `/auth/protected-only`, `/videos` (курсорная пагинация `next_cursor`), `/videos/{id}`, `/videos/upload`, `/videos/suggestions`, `/videos/{id}/comments`, `/videos/{id}/reaction`, `/channels`, `/playlists`, `/ads`, `/studio`, `/settings`.
- **Совместимость с текущим SPA**: `/api/bootstrap`, `/api/action`, `/api/upload`. Благодаря им интерфейс `index.html` / `js/*` работает с новым бэкендом без переписывания. adapter лежит в `backend/app/routers/compat.py`.

Куки: `yy_access`, `yy_refresh`, `yy_guest` (все `httpOnly`, `SameSite=Lax`), плюс поддержка `Authorization: Bearer <access_token>`.

### Ключевые файлы интерфейса

| Файл | Что делает |
| --- | --- |
| `index.html` / `styles.css` | Оболочка, иконки, фиолетовая дизайн-система |
| `js/graphics.js` | SVG-обложки и аватары, canvas-плеер |
| `js/views.js` | Рендер экранов |
| `js/app.js` | Состояние, API/офлайн-режим, маршруты, плееры, интерактив |
| `data/seed.json`, `generate_seed.py`, `js/seed.js` | Стартовые данные каталога |
| `server.py` | Запасной сервер без зависимостей |
| `Dockerfile`, `render.yaml`, `Procfile`, `DEPLOY.md` | Развёртывание |

Сброс демо-данных FastAPI: удалите `data/yubeyou_fastapi.db` и перезапустите сервер (миграции применятся при старте контейнера или вручную `py -m alembic upgrade head`).

## Про «заработать кучу бабок» честно

Это прототип продукта, не готовый коммерческий сервис. Доход в Студии — симуляция рекламных показов, чтобы обкатать механику монетизации. Для реального заработка нужны: хостинг и CDN, транскодирование (HLS/DASH), модерация, антифрод, платежи, рекламная сеть и соблюдение авторских прав. Подробнее про запуск на сервере — в [DEPLOY.md](DEPLOY.md).
