"""Репозиторий каналов и подписок."""
from sqlalchemy import func, select

from app.db.base import new_id
from app.models.channel import Channel, Subscription
from app.repositories.base import BaseRepository


class ChannelRepository(BaseRepository[Channel]):
    model = Channel

    async def get_by_handle(self, handle: str) -> Channel | None:
        stmt = select(Channel).where(Channel.handle == handle, Channel.is_deleted.is_(False))
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_by_owner(self, user_id: str) -> Channel | None:
        stmt = select(Channel).where(Channel.owner_id == user_id, Channel.is_deleted.is_(False))
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def create(self, *, owner_id: str, name: str, handle: str, description: str = "",
                     color: str = "#8B5CF6", category: str = "Мой канал") -> Channel:
        channel = Channel(id=new_id("c_"), owner_id=owner_id, name=name, handle=handle,
                          description=description, color=color, category=category, subscribers_count=1)
        self.db.add(channel)
        await self.db.flush()
        return channel

    async def add_subscribers(self, channel_id: str, delta: int) -> None:
        channel = await self.get(channel_id)
        if channel:
            channel.subscribers_count = max(0, channel.subscribers_count + delta)
            await self.db.flush()


class SubscriptionRepository(BaseRepository[Subscription]):
    model = Subscription

    async def get_pair(self, subscriber_id: str, channel_id: str) -> Subscription | None:
        stmt = select(Subscription).where(
            Subscription.subscriber_id == subscriber_id,
            Subscription.channel_id == channel_id,
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def count_for_channel(self, channel_id: str) -> int:
        stmt = select(func.count(Subscription.id)).where(
            Subscription.channel_id == channel_id, Subscription.is_deleted.is_(False)
        )
        return int((await self.db.execute(stmt)).scalar_one() or 0)

    async def subscribed_ids(self, subscriber_id: str) -> list[str]:
        stmt = select(Subscription.channel_id).where(
            Subscription.subscriber_id == subscriber_id, Subscription.is_deleted.is_(False)
        )
        return list((await self.db.execute(stmt)).scalars().all())
