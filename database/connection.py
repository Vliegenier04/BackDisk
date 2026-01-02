"""
BackDisk by Vliegenier04#0 - Database Connection
SQLAlchemy engine and session management.
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine
)
from sqlalchemy.pool import NullPool

from config import config
from utils.logger import logger


class DatabaseConnection:
    """Manages PostgreSQL database connections using SQLAlchemy async."""
    
    def __init__(self):
        self.engine: AsyncEngine | None = None
        self.session_factory: async_sessionmaker[AsyncSession] | None = None
    
    def initialize(self):
        """Initialize database engine and session factory."""
        if self.engine is not None:
            logger.warning("Database connection already initialized")
            return
        
        # Create async database URL (postgresql+asyncpg)
        db_url = config.get_database_url().replace("postgresql://", "postgresql+asyncpg://")
        
        logger.info(f"Initializing database connection to {config.DB_HOST}:{config.DB_PORT}/{config.DB_NAME}")
        
        # Create async engine
        self.engine = create_async_engine(
            db_url,
            echo=False,  # Set to True for SQL query logging
            pool_size=10,
            max_overflow=20,
            pool_pre_ping=True,
            pool_recycle=3600,
        )
        
        # Create session factory
        self.session_factory = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
        
        logger.info("✓ Database connection initialized")
    
    @asynccontextmanager
    async def get_session(self) -> AsyncGenerator[AsyncSession, None]:
        """
        Get a database session as an async context manager.
        
        Usage:
            async with db.get_session() as session:
                # Use session here
                result = await session.execute(query)
        """
        if self.session_factory is None:
            raise RuntimeError("Database not initialized. Call initialize() first.")
        
        session = self.session_factory()
        try:
            yield session
            await session.commit()
        except Exception as e:
            await session.rollback()
            logger.error(f"Database session error: {e}")
            raise
        finally:
            await session.close()
    
    async def close(self):
        """Close database engine and cleanup connections."""
        if self.engine is not None:
            await self.engine.dispose()
            logger.info("Database connection closed")
            self.engine = None
            self.session_factory = None
    
    async def create_all_tables(self):
        """Create all database tables. Use migrations in production."""
        from database.models import Base
        
        if self.engine is None:
            raise RuntimeError("Database not initialized")
        
        logger.info("Creating database tables...")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("✓ Database tables created")
    
    async def drop_all_tables(self):
        """Drop all database tables. USE WITH CAUTION!"""
        from database.models import Base
        
        if self.engine is None:
            raise RuntimeError("Database not initialized")
        
        logger.warning("Dropping all database tables...")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        logger.info("✓ Database tables dropped")


# Create singleton instance
db = DatabaseConnection()
