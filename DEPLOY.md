# Как поднять YubeYou на сервере

Приложение — обычный Python-процесс без зависимостей, слушает `0.0.0.0:$PORT` (по умолчанию 8000).

**Важно:** Redis, PostgreSQL и любые внешние сервисы не нужны — SQLite и папка `uploads/` создаются автоматически при первом запуске.
Данные хранятся в `data/yubeyou.db` (SQLite), видео — в `uploads/`.

## Вариант 0: GitHub Pages (уже включён, полностью бесплатно, без карты)

Публичный адрес: **https://sev3ntyy.github.io/YubeYou/** (появится после первого запуска Actions).
Workflow `.github/workflows/pages.yml` выкладывает только фронтенд (`index.html`, `styles.css`, `js/`).
На GitHub Pages приложение работает в офлайн-режиме: каталог, плеер, реклама, шортсы, подписки,
комментарии и Студия сохраняются в `localStorage` браузера. Загрузка своих видеофайлов на сервер
здесь недоступна — для неё нужен вариант с Python-процессом (ниже).

## Вариант 1: Render (полный бэкенд, бесплатный тариф)

1. Залейте репозиторий на GitHub.
2. Зайдите на [render.com](https://render.com) → **New + → Blueprint** → выберите репозиторий `YubeYou`.
3. Render прочитает `render.yaml`, соберёт `Dockerfile` и даст публичный адрес `https://yubeyou-....onrender.com`.

> На бесплатном тарифе нет постоянного диска: при рестарте сервиса SQLite и загруженные видео сбрасываются к стартовому каталогу. Для сохранения данных включите платный Disk и смонтируйте его в `/app/data` и `/app/uploads`, либо используйте VPS.

## Вариант 2: Railway / Fly.io

Они автоматически подхватят `Dockerfile` или `Procfile` и передадут переменную `PORT`.
В Railway: **New Project → Deploy from GitHub repo** → выбрать `YubeYou`.

## Вариант 3: свой VPS (данные сохраняются навсегда)

```bash
git clone https://github.com/<ваш-логин>/YubeYou.git
cd YubeYou
python3 server.py   # или через systemd / pm2 / supervisor
```

Пример systemd-юнита `/etc/systemd/system/yubeyou.service`:

```ini
[Unit]
Description=YubeYou video hosting
After=network.target

[Service]
WorkingDirectory=/opt/YubeYou
ExecStart=/usr/bin/python3 server.py
Restart=always
Environment=PORT=8000
Environment=HOST=0.0.0.0

[Install]
WantedBy=multi-user.target
```

Дальше: `systemctl enable --now yubeyou` и проксируйте Nginx на `127.0.0.1:8000` (обязательно с SSL через Let's Encrypt).

## Переменные окружения

| Переменная | По умолчанию | Что делает |
| --- | --- | --- |
| `PORT` | `8000` | Порт, который задаёт хостинг (Render/Railway/Fly задают сами) |
| `HOST` | `0.0.0.0` | Адрес прослушивания |

## Важно перед публичным запуском

- Смените название/логотип при желании и не используйте чужие видео и товарные знаки.
- SQLite и локальные файлы подходят для прототипа и одного сервера; для реальной нагрузки нужны отдельная БД (PostgreSQL) и объектное хранилище + CDN + транскодирование.
- Добавьте HTTPS (на бесплатных хостингах он включается автоматически), иначе браузеры могут ограничить загрузку и доступ к микрофону/камере.
