"""Conexión asíncrona a PostgreSQL usando SQLAlchemy."""
from __future__ import annotations

# stdlib
import logging
from collections.abc import AsyncGenerator

# terceros
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# locales
from app.core.config import settings

logger = logging.getLogger(__name__)

engine = create_async_engine(
    settings.postgres_url,
    echo=False,
    pool_size=5,
    max_overflow=10,
)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """Dependency de FastAPI que provee una sesión asíncrona."""
    async with async_session_factory() as session:
        try:
            yield session
        finally:
            await session.close()
