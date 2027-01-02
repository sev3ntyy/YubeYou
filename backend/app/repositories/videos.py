"""Репозиторий видео, реакций, просмотров и рекламных событий."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, or_, select

from app.db.base import new_id
from app.models.video import AdEvent, Video, VideoReaction, VideoView
from app.repositories.base import BaseRepository, encode_cursor


class VideoRepository(BaseRepository[Video]):
    model = Video

    async def get_visible(self, video_id: str) -> Video | None:
        stmt = select(Video).where(Video.id == video_id, Video.is_deleted.is_(False))
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def feed(
        self, *, cursor: str | None = None, limit: int = 24,
        category: str | None = None, q: str | None = None,
        channel_id: str | None = None, is_short: bool | None = None,
        owner_key: str | None = None,
    ) -> tuple[list[Video], str | None]:
        """Курсорная лента с фильтрами (индексы описаны в модели Video)."""
        stmt = select(Video).where(
            Video.is_deleted.is_(False),
            Video.status == "ready",
            Video.visibility == "public",
        )
        if category:
            stmt = stmt.where(Video.category == category)
        if channel_id:
            stmt = stmt.where(Video.channel_id == channel_id)
        if is_short is not None:
            stmt = stmt.where(Video.is_short.is_(is_short))
        if owner_key:
            stmt = stmt.where(Video.owner_key == owner_key)
        if q:
            like = f"%{q.strip()}%"
            stmt = stmt.where(or_(Video.title.ilike(like), Video.description.ilike(like)))
        stmt = self.apply_cursor(stmt, Video, cursor, descending=True)
        stmt = stmt.order_by(Video.created_at.desc(), Video.id.desc()).limit(limit + 1)
        rows = list((await self.db.execute(stmt)).scalars().all())
        has_more = len(rows) > limit
        rows = rows[:limit]
        next_cursor = encode_cursor(rows[-1].created_at, rows[-1].id) if has_more and rows else None
        return rows, next_cursor

    async def suggestions(self, q: str, limit: int = 8) -> list[str]:
        """Автодополнение поиска по названиям."""
        stmt = select(Video.title).where(
            Video.title.ilike(f"%{q.strip()}%"),
            Video.is_deleted.is_(False),
            Video.visibility == "public",
        ).limit(limit)
        return list((await self.db.execute(stmt)).scalars().all())

    async def increment(self, video_id: str, **fields: int) -> None:
        """Атомарно увеличивает счётчики (views / likes / comments)."""
        video = await self.get(video_id)
        if video:
            for name, delta in fields.items():
                setattr(video, name, max(0, getattr(video, name) + delta))
            await self.db.flush()

    async def create(self, **kwargs) -> Video:
        row = Video(id=kwargs.pop("id", None) or new_id("v_"), **kwargs)
        self.db.add(row)
        await self.db.flush()
        return row

    async def total_views(self, owner_key: str | None = None) -> int:
        stmt = select(func.coalesce(func.sum(Video.views_count), 0)).where(Video.is_deleted.is_(False))
        if owner_key:
            stmt = stmt.where(Video.owner_key == owner_key)
        return int((await self.db.execute(stmt)).scalar_one() or 0)


class VideoReactionRepository(BaseRepository[VideoReaction]):
    model = VideoReaction

    async def get_pair(self, owner_key: str, video_id: str) -> VideoReaction | None:
        stmt = select(VideoReaction).where(
            VideoReaction.owner_key == owner_key,
            VideoReaction.video_id == video_id,
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def liked_ids(self, owner_key: str) -> list[str]:
        stmt = select(VideoReaction.video_id).where(
            VideoReaction.owner_key == owner_key,
            VideoReaction.value == "like",
            VideoReaction.is_deleted.is_(False),
        )
        return list((await self.db.execute(stmt)).scalars().all())

    async def disliked_ids(self, owner_key: str) -> list[str]:
        stmt = select(VideoReaction.video_id).where(
            VideoReaction.owner_key == owner_key,
            VideoReaction.value == "dislike",
            VideoReaction.is_deleted.is_(False),
        )
        return list((await self.db.execute(stmt)).scalars().all())


class VideoViewRepository(BaseRepository[VideoView]):
    model = VideoView

    async def create(self, *, video_id: str, owner_key: str | None, ip_hash: str | None, watch_sec: int = 0) -> VideoView:
        row = VideoView(id=new_id("vv_"), video_id=video_id, owner_key=owner_key,
                        ip_hash=ip_hash, watch_sec=watch_sec)
        self.db.add(row)
        await self.db.flush()
        return row

    async def last_24h_count(self) -> int:
        since = datetime.now(timezone.utc) - timedelta(days=1)
        stmt = select(func.count(VideoView.id)).where(
            VideoView.created_at >= since, VideoView.is_deleted.is_(False)
        )
        return int((await self.db.execute(stmt)).scalar_one() or 0)


class AdEventRepository(BaseRepository[AdEvent]):
    model = AdEvent

    async def create(self, *, video_id: str | None, owner_key: str | None,
                     slot: str, revenue_rub: Decimal) -> AdEvent:
        row = AdEvent(id=new_id("ad_"), video_id=video_id, owner_key=owner_key,
                      slot=slot, revenue_rub=revenue_rub)
        self.db.add(row)
        await self.db.flush()
        return row

    async def total_revenue(self, owner_key: str | None = None) -> Decimal:
        stmt = select(func.coalesce(func.sum(AdEvent.revenue_rub), 0)).where(AdEvent.is_deleted.is_(False))
        if owner_key:
            stmt = stmt.where(AdEvent.owner_key == owner_key)
        return Decimal(str((await self.db.execute(stmt)).scalar_one() or 0))

    async def daily_revenue(self) -> list[tuple[str, Decimal]]:
        """Разбивка дохода по дням для графика Студии."""
        day = func.date(AdEvent.created_at)
        stmt = select(day, func.coalesce(func.sum(AdEvent.revenue_rub), 0)).where(
            AdEvent.is_deleted.is_(False)
        ).group_by(day).order_by(day)
        return [(str(r[0]), Decimal(str(r[1]))) for r in (await self.db.execute(stmt)).all()]
