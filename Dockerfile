FROM python:3.12-slim

WORKDIR /app

# Сначала зависимости, чтобы Docker кэшировал слой при правках кода
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Бэкенд (FastAPI + Alembic) и существующий SPA-фронтенд
COPY backend ./backend
COPY server.py generate_seed.py README.md ./
COPY data/seed.json ./data/seed.json
COPY index.html styles.css ./
COPY js ./js

# Папки, в которых живут SQLite-БД и загрузки пользователей
RUN mkdir -p /app/data /app/uploads

ENV PORT=8000
ENV PYTHONUNBUFFERED=1
EXPOSE 8000

# Миграции применяются при старте контейнера, затем поднимается FastAPI
CMD ["sh", "-c", "cd /app/backend && alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
