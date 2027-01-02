"""Репозиторий комментариев и реакций на них."""
from sqlalchemy import func, select

from app.db.base import new_id
from app.models.comment import Comment, CommentReaction
from app.repositories.base import BaseRepository


class CommentRepository(BaseRepository[Comment]):
    model = Comment

    async def for_video(self, video_id: str, limit: int = 200) -> list[Comment]:
        """Все живые комментарии видео в хронологическом порядке (дерево строится в сервисе)."""
        stmt = select(Comment).where(
            Comment.video_id == video_id, Comment.is_deleted.is_(False)
        ).order_by(Comment.created_at.asc(), Comment.id.asc()).limit(limit)
        return list((await self.db.execute(stmt)).scalars().all())

    async def create(self, *, video_id: str, owner_key: str, author: str,
                     body: str, parent_id: str | None = None, color: str = "#8B5CF6") -> Comment:
        row = Comment(id=new_id("cm_"), video_id=video_id, owner_key=owner_key,
                      author=author, body=body, parent_id=parent_id, color=color)
        self.db.add(row)
        await self.db.flush()
        return row

    async def increment_likes(self, comment_id: str, delta: int) -> None:
        row = await self.get(comment_id)
        if row:
            row.likes_count = max(0, row.likes_count + delta)
            await self.db.flush()

    async def count_for_video(self, video_id: str) -> int:
        stmt = select(func.count(Comment.id)).where(
            Comment.video_id == video_id, Comment.is_deleted.is_(False)
        )
        return int((await self.db.execute(stmt)).scalar_one() or 0)


class CommentReactionRepository(BaseRepository[CommentReaction]):
    model = CommentReaction

    async def get_pair(self, comment_id: str, owner_key: str) -> CommentReaction | None:
        stmt = select(CommentReaction).where(
            CommentReaction.comment_id == comment_id,
            CommentReaction.owner_key == owner_key,
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def liked_ids(self, owner_key: str) -> list[str]:
        stmt = select(CommentReaction.comment_id).where(
            CommentReaction.owner_key == owner_key,
            CommentReaction.is_deleted.is_(False),
        )
        return list((await self.db.execute(stmt)).scalars().all())
