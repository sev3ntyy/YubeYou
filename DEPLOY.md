# Как поднять YubeYou на сервере

Основной сервер — асинхронный **FastAPI** (`backend/app/main.py`), слушает `0.0.0.0:$PORT` (по умолчанию 8000). При старте контейнера применяются миграции Alembic, затем поднимается `uvicorn`.

**Важно:** Redis, PostgreSQL и любые внешние сервисы не нужны — SQLite и папка `uploads/` создаются автоматически. Данные хранятся в `data/yubeyou_fastapi.db` (SQLite), видео — в `uploads/`. Никаких карт и платных тарифов.

## Вариант 0: GitHub Pages (уже включён, полностью бесплатно, без карты)

Публичный адрес: **https://sev3ntyy.github.io/YubeYou/**.
Workflow `.github/workflows/pages.yml` выкладывает только фронтенд (`index.html`, `styles.css`, `js/`).
На GitHub Pages приложение работает в офлайн-режиме: каталог, плеер, реклама, шортсы, подписки,
комментарии и Студия сохраняются в `localStorage` браузера. Загрузка видеофайлов на сервер
здесь недоступна — для неё нужен вариант с Python-процессом (ниже).

## Вариант 1: Render (полный FastAPI-бэкенд, бесплатный тариф)

1. Залейте репозиторий на GitHub.
2. Зайдите на [render.com](https://render.com) → **New + → Blueprint** → выберите репозиторий `YubeYou`.
3. Render прочитает `render.yaml`, соберёт `Dockerfile` и даст публичный адрес `https://yubeyou-....onrender.com`.
   `JWT_SECRET` генерируется автоматически в настройках сервиса.

> На бесплатном тарифе нет постоянного диска: при рестарте сервиса SQLite и загруженные видео сбрасываются к стартовому каталогу. Для сохранения данных включите платный Disk и смонтируйте его в `/app/data` и `/app/uploads`, либо используйте VPS.

## Вариант 2: Railway / Fly.io

Они автоматически подхватят `Dockerfile` или `Procfile` и передадут переменную `PORT`.
В Railway: **New Project → Deploy from GitHub repo** → выбрать `YubeYou`.

## Вариант 3: свой VPS (данные сохраняются навсегда)

```bash
git clone https://github.com/<ваш-логин>/YubeYou.git
cd YubeYou
python3 -m venv .venv && . .venv/bin/activate
pip install -r backend/requirements.txt
cd backend && alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Пример systemd-юнита `/etc/systemd/system/yubeyou.service`:

```ini
[Unit]
Description=YubeYou video hosting (FastAPI)
After=network.target

[Service]
WorkingDirectory=/opt/YubeYou/backend
ExecStart=/opt/YubeYou/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
Restart=always
Environment=ENV=production
Environment=JWT_SECRET=замените-на-длинную-случайную-строку

[Install]
WantedBy=multi-user.target
```

Дальше: `systemctl enable --now yubeyou` и проксируйте Nginx на `127.0.0.1:8000` (обязательно с SSL через Let's Encrypt).

## Переменные окружения

Задаются в `backend/.env` (шаблон `backend/.env.example`) или переменными окружения хостинга.

| Переменная | По умолчанию | Что делает |
| --- | --- | --- |
| `PORT` | `8000` | Порт, который задаёт хостинг (Render/Railway/Fly задают сами) |
| `ENV` | `development` | Имя окружения в `/health` |
| `DATABASE_URL` | `sqlite+aiosqlite:///../data/yubeyou_fastapi.db` | URL БД; при переходе на PostgreSQL заменить на `postgresql+asyncpg://...` |
| `JWT_SECRET` | dev-секрет (обязательно сменить!) | Подпись JWT access/refresh |
| `JWT_ACCESS_MINUTES` | `15` | Время жизни access-токена |
| `JWT_REFRESH_DAYS` | `30` | Время жизни refresh-токена |
| `UPLOAD_DIR` | `../uploads` | Папка загруженных видеофайлов |
| `MAX_UPLOAD_MB` | `200` | Максимальный размер одного файла |
| `FFMPEG_ENABLED` | `false` | Заготовка под транскодирование в HLS |

## Полезные команды для обучения

```powershell
cd backend
py -m alembic current             # текущая версия схемы
py -m alembic upgrade head        # применить миграции
py -m alembic revision --autogenerate -m "описание изменения"
py -m uvicorn app.main:app --reload --port 8001
```

## Важно перед публичным запуском

- Обязательно задайте собственный длинный `JWT_SECRET`; без него токены подписываются демонстрационным секретом.
- Смените название/логотип при желании и не используйте чужие видео и товарные знаки.
- SQLite и локальные файлы подходят для прототипа и одного сервера; для реальной нагрузки нужны отдельная БД (PostgreSQL), объектное хранилище (MinIO/S3) + CDN + транскодирование (FFmpeg/HLS). Абстракции `Storage` и `VideoProcessor` уже подготовлены в `backend/app/services/`.
- Добавьте HTTPS (на бесплатных хостингах он включается автоматически), иначе браузеры могут ограничить загрузку и доступ к микрофону/камере.
