"""GEO Storage (database)."""

import random
from typing import AsyncGenerator, Optional

from models import Base, Geo
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import joinedload


class Database:
    """
    Database storage.
    """

    def __init__(self) -> None:
        self.engine = None
        self.session_maker = None

    def init(
        self,
        url: str,
        echo: bool = False,
        connect_args: dict = None,
    ) -> None:
        """
        Initialize the engine.
        For SQLite use: 'sqlite+aiosqlite:///./test.db'
        For Postgres use: 'postgresql+asyncpg://user:pass@localhost/db'
        """

        if url.startswith("sqlite://"):
            url = url.replace("sqlite://", "sqlite+aiosqlite://", 1)
            if connect_args is None:
                connect_args = {"check_same_thread": False}

        self.engine = create_async_engine(
            url,
            echo=echo,
            connect_args=connect_args,
        )

        self.session_maker = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )

    async def create_tables(self) -> None:
        """Init database tables."""
        if self.engine is None:
            raise RuntimeError("database not init'ed.")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def drop_tables(self) -> None:
        """Drop all tables."""
        if self.engine is None:
            raise RuntimeError("database not init'ed.")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)

    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """Get a new session for FastAPI handlers."""
        if self.session_maker is None:
            raise RuntimeError("database not init'ed.")
        async with self.session_maker() as session:
            yield session


db = Database()


class GeoManager:
    """
    Manager for Geo objects.

    NB:
    - database is read-only
    - object ids are sequential, starting from 1
    """

    max_id: Optional[int] = None

    @classmethod
    async def get_geo(cls, session: AsyncSession, geo_id: Optional[int] = None) -> Optional[Geo]:
        """Get a Geo object by id or random if geo_id is None."""
        if geo_id is None:
            count = await cls.get_geo_max_id(session)
            if count == 0:
                return None
            geo_id = random.randint(1, count)
        return await cls.get_geo_by_id(session, geo_id)

    @classmethod
    async def get_geo_by_id(cls, session: AsyncSession, geo_id: int) -> Optional[Geo]:
        """Get a Geo object by id."""
        stmt = select(Geo).options(joinedload(Geo.mapa)).where(Geo.id == geo_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @classmethod
    async def get_geo_max_id(cls, session: AsyncSession) -> int:
        """Get maximum Geo id."""
        if cls.max_id is None:
            stmt = select(func.max(Geo.id))
            result = await session.execute(stmt)
            val = result.scalar()
            cls.max_id = val
        return cls.max_id or 0

    @classmethod
    async def save(cls, session: AsyncSession, obj: Base) -> Base:
        """Save DB object."""
        session.add(obj)
        await session.commit()
        await session.refresh(obj)
        return obj

    @classmethod
    async def delete(cls, session: AsyncSession, obj: Base) -> None:
        """Delete DB object."""
        await session.delete(obj)
        await session.commit()
