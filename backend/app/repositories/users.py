"""Репозиторий пользователей и refresh-токенов."""
from sqlalchemy import or_, select

from app.db.base import new_id, utcnow
from app.models.user import RefreshToken, User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    model = User

    async def find_by_login(self, login: str) -> User | None:
        """Ищет пользователя по имени или email."""
        stmt = select(User).where(
            or_(User.username == login, User.email == login),
            User.is_deleted.is_(False),
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def exists_username(self, username: str) -> bool:
        stmt = select(User.id).where(User.username == username, User.is_deleted.is_(False))
        return (await self.db.execute(stmt)).scalar_one_or_none() is not None

    async def exists_email(self, email: str) -> bool:
        stmt = select(User.id).where(User.email == email, User.is_deleted.is_(False))
        return (await self.db.execute(stmt)).scalar_one_or_none() is not None

    async def create(self, *, email: str, username: str, password_hash: str, avatar_url: str | None = None) -> User:
        user = User(id=new_id("u_"), email=email, username=username,
                    password_hash=password_hash, avatar_url=avatar_url)
        self.db.add(user)
        await self.db.flush()
        return user


class RefreshTokenRepository(BaseRepository[RefreshToken]):
    model = RefreshToken

    async def find_active(self, token_hash: str) -> RefreshToken | None:
        """Находит неотозванный и неистёкший refresh-токен."""
        stmt = select(RefreshToken).where(
            RefreshToken.token_hash == token_hash,
            RefreshToken.revoked_at.is_(None),
            RefreshToken.expires_at > utcnow(),
            RefreshToken.is_deleted.is_(False),
        )
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def create(self, *, user_id: str, token_hash: str, expires_at) -> RefreshToken:
        row = RefreshToken(id=new_id("rt_"), user_id=user_id,
                           token_hash=token_hash, expires_at=expires_at)
        self.db.add(row)
        await self.db.flush()
        return row

    async def revoke(self, row: RefreshToken) -> None:
        row.revoked_at = utcnow()
        await self.soft_delete(row)
