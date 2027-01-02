"""Комментарии с вложенностью и реакции на них."""
from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdentifierMixin, SoftDeleteMixin, TimestampMixin


class Comment(IdentifierMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Комментарий к видео; parent_id образует дерево ответов."""

    __tablename__ = "comments"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    video_id: Mapped[str] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"), nullable=False)
    owner_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    author: Mapped[str] = mapped_column(String(64), nullable=False)
    color: Mapped[str] = mapped_column(String(32), default="#8B5CF6", nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    likes_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("comments.id", ondelete="CASCADE"), nullable=True)

    # Курсорная пагинация дерева комментариев одного видео
    __table_args__ = (
        Index("ix_comments_tree_cursor", "video_id", "parent_id", "is_deleted", "created_at", "id"),
    )


class CommentReaction(IdentifierMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Лайк комментария."""

    __tablename__ = "comment_reactions"

    id: Mapped[str] = mapped_column(String(48), primary_key=True)
    comment_id: Mapped[str] = mapped_column(ForeignKey("comments.id", ondelete="CASCADE"), nullable=False, index=True)
    owner_key: Mapped[str] = mapped_column(String(64), nullable=False)

    __table_args__ = (
        UniqueConstraint("comment_id", "owner_key", name="uq_comment_reaction_owner"),
    )
