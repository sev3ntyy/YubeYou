"""Загрузка стартового каталога из data/seed.json в БД."""
import json
from pathlib import Path

from sqlalchemy import func, select

from app.config import ROOT_DIR
from app.models.channel import Channel
from app.models.comment import Comment
from app.models.video import Video

SEED_PATH = ROOT_DIR / "data" / "seed.json"


def load_seed() -> dict:
    """Читает стартовые данные (channel/video/comment/state/analytics)."""
    return json.loads(SEED_PATH.read_text(encoding="utf-8"))


async def ensure_seeded(db) -> None:
    """При первом запуске наполняет пустую БД демо-каталогом."""
    count = (await db.execute(select(func.count(Video.id)))).scalar_one()
    if count:
        return
    seed = load_seed()
    for c in seed["channels"]:
        db.add(Channel(
            id=c["id"], owner_id="seed_owner", name=c["name"], handle=c["handle"],
            description=c.get("description", ""), color=c.get("color", "#8B5CF6"),
            category=c.get("category", "Мой канал"), verified=bool(c.get("verified")),
            subscribers_count=int(c.get("subscribers", 0)),
        ))
    for v in seed["videos"]:
        db.add(Video(
            id=v["id"], channel_id=v["channelId"], title=v["title"],
            description=v.get("description", ""), category=v.get("category", "Другое"),
            tags=v.get("tags", []), views_count=int(v.get("views", 0)),
            likes_count=int(v.get("likes", 0)), dislikes_count=int(v.get("dislikes", 0)),
            duration_sec=int(v.get("duration", 0)), created_at=_parse_date(v.get("createdAt")),
            palette=v.get("palette", ["#8B5CF6", "#D946EF"]), motif=v.get("motif", "grid"),
            badge=v.get("badge"), is_short=bool(v.get("isShort")),
            monetized=bool(v.get("monetized", True)), ad_slots=v.get("adSlots", []),
            original_url=v.get("videoUrl"), hls_url=None, thumbnail_url=None,
            status="ready", visibility="public",
        ))
    for cm in seed["comments"]:
        db.add(Comment(
            id=cm["id"], video_id=cm["videoId"], owner_key="guest:seed",
            author=cm.get("author", "Зритель"), body=cm["text"],
            likes_count=int(cm.get("likes", 0)), parent_id=cm.get("parentId"),
            created_at=_parse_date(cm.get("createdAt")),
        ))
    await db.commit()


def _parse_date(value) -> "datetime":
    """Превращает числовой timestamp или ISO-строку из сида в naive UTC datetime."""
    from datetime import datetime, timezone
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc).replace(tzinfo=None)
    if isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return dt.astimezone(timezone.utc).replace(tzinfo=None) if dt.tzinfo else dt
        except ValueError:
            pass
    return datetime.now(timezone.utc).replace(tzinfo=None)
