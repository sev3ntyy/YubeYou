"""Смоук-тест API на временной SQLite-БД.

Запуск: py -m unittest discover -s tests -p "smoke_test.py" -v
Зависимости: см. ../requirements.txt (httpx уже включён).
"""
import asyncio
import os
import tempfile
import unittest
from pathlib import Path

# Настройки читаются один раз при импорте, поэтому задаём их до импорта app
_TMP_DIR = tempfile.mkdtemp(prefix="yubeyou_smoke_")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{Path(_TMP_DIR, 'smoke.db').as_posix()}"
os.environ["JWT_SECRET"] = "smoke-test-secret-please-change-in-real-env"
os.environ["UPLOAD_DIR"] = _TMP_DIR

import httpx  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

from app.config import settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.main import app  # noqa: E402


class YubeYouSmokeTest(unittest.TestCase):
    """Проверяет весь путь запроса: роутер → сервис → репозиторий → БД."""

    @classmethod
    def setUpClass(cls):
        async def init_db():
            engine = create_async_engine(settings.db_path_or_url)
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            await engine.dispose()
        asyncio.run(init_db())

    def setUp(self):
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        )

    def tearDown(self):
        asyncio.run(self.client.aclose())

    def test_full_flow(self):
        async def run():
            c = self.client
            r = await c.get("/health")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json()["status"], "ok")

            # Совместимость с SPA: сид наполняет 8 каналов / 28 видео / 79 комментариев
            boot = (await c.get("/api/bootstrap")).json()
            self.assertEqual(len(boot["channels"]), 8)
            self.assertEqual(len(boot["videos"]), 28)
            self.assertEqual(len(boot["comments"]), 79)

            # Курсорная пагинация без повторов
            seen = []
            cursor = None
            for _ in range(3):
                params = {"limit": 10}
                if cursor:
                    params["cursor"] = cursor
                page = (await c.get("/api/v1/videos", params=params)).json()
                seen.extend(item["id"] for item in page["items"])
                cursor = page["next_cursor"]
                if not cursor:
                    break
            self.assertEqual(len(seen), len(set(seen)))
            self.assertGreater(len(seen), 20)

            # Реакции и комментарии
            like = (await c.post("/api/v1/videos/v1/reaction", json={"value": "like"})).json()
            self.assertEqual(like["value"], "like")
            cm = (await c.post("/api/v1/videos/v1/comments", json={"body": "Тест комментария"})).json()
            self.assertEqual(cm["text"], "Тест комментария")

            # Регистрация, защищённый маршрут, ротация refresh, выход
            reg = await c.post("/api/v1/auth/register", json={
                "email": "viewer@example.com", "username": "viewer", "password": "secret123"
            })
            self.assertEqual(reg.status_code, 201)
            self.assertEqual((await c.get("/api/v1/auth/me")).json()["username"], "viewer")
            self.assertEqual((await c.get("/api/v1/auth/protected-only")).status_code, 200)
            self.assertEqual((await c.post("/api/v1/auth/refresh")).status_code, 200)
            self.assertEqual((await c.post("/api/v1/auth/logout")).status_code, 200)

            # Legacy-действия SPA
            for action, payload in [
                ("setLikes", {"videoId": "v1", "liked": True, "disliked": False}),
                ("setWatchLater", {"videoId": "v1", "save": True}),
                ("setSubscribe", {"channelId": "c_code", "subscribe": True}),
                ("recordView", {"videoId": "v1"}),
                ("recordAd", {"videoId": "v1", "revenue": 0.25}),
                ("setSettings", {"settings": {"rpm": 140}}),
                ("updateChannel", {"channel": {"name": "Мой канал 2"}}),
            ]:
                res = await c.post("/api/action", json={"type": action, "payload": payload})
                self.assertEqual(res.status_code, 200, f"{action}: {res.text}")

            # Загрузка файла, раздача с Range и мягкое удаление через addVideo/deleteVideo
            payload = b"\x00\x00\x00\x18ftypmp42" + b"x" * 128
            up = (await c.post("/api/upload", files={"file": ("clip.mp4", payload, "video/mp4")})).json()
            self.assertTrue(up["ok"])
            self.assertEqual((await c.get(up["url"])).content, payload)
            part = await c.get(up["url"], headers={"Range": "bytes=0-7"})
            self.assertEqual(part.status_code, 206)
            self.assertEqual(len(part.content), 8)

            added = (await c.post("/api/action", json={
                "type": "addVideo", "payload": {"video": {"id": "u_smoke1", "title": "Тест", "videoUrl": up["url"]}}
            })).json()
            self.assertEqual(added["video"]["id"], "u_smoke1")
            self.assertEqual((await c.get("/api/v1/videos/u_smoke1")).status_code, 200)
            self.assertEqual((await c.post("/api/action", json={
                "type": "deleteVideo", "payload": {"videoId": "u_smoke1"}
            })).status_code, 200)
            self.assertEqual((await c.get("/api/v1/videos/u_smoke1")).status_code, 404)

            # Студия отдаёт KPI
            studio = (await c.get("/api/v1/studio")).json()
            self.assertIn("adRevenue", studio)
            self.assertIn("dailyRevenue", studio)

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
