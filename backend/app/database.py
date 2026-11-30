from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.models import Base
from app import enterprise_models  # register additive tables

engine = create_async_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session


async def init_db() -> None:
    async with engine.begin() as connection:
        # Serialize additive schema initialization across API replicas.
        await connection.execute(text("SELECT pg_advisory_xact_lock(8741201)"))
        await connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await connection.run_sync(Base.metadata.create_all)
        await connection.execute(text("""
            CREATE TABLE IF NOT EXISTS incident_embeddings (
                incident_id uuid NOT NULL REFERENCES failure_incidents(id) ON DELETE CASCADE,
                model varchar(255) NOT NULL,
                embedding vector(1536) NOT NULL,
                created_at timestamptz NOT NULL DEFAULT now(),
                PRIMARY KEY (incident_id, model)
            )
        """))
        await connection.execute(text("""
            CREATE INDEX IF NOT EXISTS ix_incident_embeddings_hnsw
            ON incident_embeddings USING hnsw (embedding vector_cosine_ops)
        """))
