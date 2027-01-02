"""Репозиторий лёгкого JSON-состояния SPA (гостевые настройки и аналитика)."""
import copy

from sqlalchemy import select

from app.models.state import ClientState
from app.repositories.base import BaseRepository


class StateRepository(BaseRepository[ClientState]):
    model = ClientState

    async def get(self, owner_key: str) -> ClientState | None:
        stmt = select(ClientState).where(
            ClientState.owner_key == owner_key, ClientState.is_deleted.is_(False)
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def snapshot(self, owner_key: str, default_state: dict, default_analytics: dict) -> tuple[dict, dict]:
        """Отдаёт копию состояния; при отсутствии строки создаёт её из дефолтов."""
        row = await self.get(owner_key)
        if row:
            return copy.deepcopy(row.state), copy.deepcopy(row.analytics)
        row = ClientState(id=owner_key, owner_key=owner_key,
                          state=copy.deepcopy(default_state), analytics=copy.deepcopy(default_analytics))
        self.db.add(row)
        await self.db.flush()
        return copy.deepcopy(row.state), copy.deepcopy(row.analytics)

    async def save(self, owner_key: str, state: dict | None = None, analytics: dict | None = None) -> None:
        """Сохраняет обновлённый снимок в БД."""
        row = await self.get(owner_key)
        if not row:
            row = ClientState(id=owner_key, owner_key=owner_key, state={}, analytics={})
            self.db.add(row)
        if state is not None:
            row.state = state
        if analytics is not None:
            row.analytics = analytics
        await self.db.flush()
