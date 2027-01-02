"""Репозиторий плейлистов, элементов и истории просмотров."""
from sqlalchemy import select

from app.db.base import new_id
from app.models.playlist import Playlist, PlaylistItem, WatchHistory
from app.repositories.base import BaseRepository


class PlaylistRepository(BaseRepository[Playlist]):
    model = Playlist

    async def for_owner(self, owner_key: str) -> list[Playlist]:
        stmt = select(Playlist).where(
            Playlist.owner_key == owner_key, Playlist.is_deleted.is_(False)
        ).order_by(Playlist.created_at.asc())
        return list((await self.db.execute(stmt)).scalars().all())

    async def get_system(self, owner_key: str, name: str) -> Playlist | None:
        stmt = select(Playlist).where(
            Playlist.owner_key == owner_key, Playlist.name == name,
            Playlist.is_system.is_(True), Playlist.is_deleted.is_(False),
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def create(self, *, owner_key: str, name: str, description: str = "",
                     is_system: bool = False) -> Playlist:
        row = Playlist(id=new_id("pl_"), owner_key=owner_key, name=name,
                       description=description, is_system=is_system)
        self.db.add(row)
        await self.db.flush()
        return row


class PlaylistItemRepository(BaseRepository[PlaylistItem]):
    model = PlaylistItem

    async def get_pair(self, playlist_id: str, video_id: str) -> PlaylistItem | None:
        stmt = select(PlaylistItem).where(
            PlaylistItem.playlist_id == playlist_id,
            PlaylistItem.video_id == video_id,
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def for_playlist(self, playlist_id: str) -> list[PlaylistItem]:
        stmt = select(PlaylistItem).where(
            PlaylistItem.playlist_id == playlist_id, PlaylistItem.is_deleted.is_(False)
        ).order_by(PlaylistItem.position.asc(), PlaylistItem.created_at.asc())
        return list((await self.db.execute(stmt)).scalars().all())

    async def create(self, *, playlist_id: str, video_id: str, position: int = 0) -> PlaylistItem:
        row = PlaylistItem(id=new_id("pi_"), playlist_id=playlist_id,
                           video_id=video_id, position=position)
        self.db.add(row)
        await self.db.flush()
        return row


class WatchHistoryRepository(BaseRepository[WatchHistory]):
    model = WatchHistory

    async def get_pair(self, owner_key: str, video_id: str) -> WatchHistory | None:
        stmt = select(WatchHistory).where(
            WatchHistory.owner_key == owner_key, WatchHistory.video_id == video_id
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def recent(self, owner_key: str, limit: int = 50) -> list[WatchHistory]:
        stmt = select(WatchHistory).where(
            WatchHistory.owner_key == owner_key, WatchHistory.is_deleted.is_(False)
        ).order_by(WatchHistory.updated_at.desc()).limit(limit)
        return list((await self.db.execute(stmt)).scalars().all())

    async def create(self, *, owner_key: str, video_id: str, position_sec: int = 0) -> WatchHistory:
        row = WatchHistory(id=new_id("wh_"), owner_key=owner_key,
                           video_id=video_id, position_sec=position_sec)
        self.db.add(row)
        await self.db.flush()
        return row
