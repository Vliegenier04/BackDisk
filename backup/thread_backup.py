"""
BackDisk by Vliegenier04#0 - Thread Backup
Backs up Discord threads.
"""

from typing import List
import discord
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Thread
from utils.logger import logger


class ThreadBackup:
    """Handles backup of Discord threads."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def backup_threads(self, guild: discord.Guild) -> int:
        """
        Backup all threads from a guild.
        
        Args:
            guild: Discord guild object
            
        Returns:
            Number of threads backed up
        """
        logger.info(f"Backing up threads for {guild.name}...")
        
        try:
            thread_count = 0
            
            # Backup active threads
            for thread in guild.threads:
                await self._backup_single_thread(thread)
                thread_count += 1
            
            await self.session.commit()
            
            logger.info(f"✓ Backed up {thread_count} threads")
            return thread_count
            
        except Exception as e:
            logger.error(f"Failed to backup threads: {e}")
            await self.session.rollback()
            raise
    
    async def backup_channel_threads(self, channel: discord.TextChannel) -> int:
        """
        Backup threads from a specific channel.
        
        Args:
            channel: Discord text channel
            
        Returns:
            Number of threads backed up
        """
        logger.info(f"Backing up threads from #{channel.name}...")
        
        try:
            thread_count = 0
            
            # Get active threads
            active_threads = channel.threads
            for thread in active_threads:
                await self._backup_single_thread(thread)
                thread_count += 1
            
            # Get archived threads (public)
            try:
                async for thread in channel.archived_threads(limit=100):
                    await self._backup_single_thread(thread)
                    thread_count += 1
            except discord.Forbidden:
                logger.warning(f"No permission to access archived threads in #{channel.name}")
            
            await self.session.commit()
            
            logger.info(f"✓ Backed up {thread_count} threads from #{channel.name}")
            return thread_count
            
        except Exception as e:
            logger.error(f"Failed to backup threads from #{channel.name}: {e}")
            await self.session.rollback()
            raise
    
    async def _backup_single_thread(self, thread: discord.Thread) -> None:
        """
        Backup a single thread.
        
        Args:
            thread: Discord thread object
        """
        # Check if thread already exists
        stmt = select(Thread).where(Thread.id == thread.id)
        result = await self.session.execute(stmt)
        existing = result.scalar_one_or_none()
        
        # Get parent channel ID
        parent_channel_id = thread.parent_id
        
        if existing:
            # Update existing thread
            existing.name = thread.name
            existing.archived = thread.archived
            existing.locked = thread.locked
            existing.message_count = thread.message_count or 0
            logger.debug(f"  Updated thread: {thread.name}")
        else:
            # Create new thread
            db_thread = Thread(
                id=thread.id,
                parent_channel_id=parent_channel_id,
                name=thread.name,
                owner_id=thread.owner_id,
                created_at=thread.created_at.replace(tzinfo=None),
                archived=thread.archived,
                locked=thread.locked,
                auto_archive_duration=thread.auto_archive_duration,
                message_count=thread.message_count or 0
            )
            self.session.add(db_thread)
            logger.debug(f"  Created thread: {thread.name} (Archived: {thread.archived})")
    
    async def get_threads(self, channel_id: int) -> List[Thread]:
        """
        Get all threads for a channel from database.
        
        Args:
            channel_id: Discord channel ID
            
        Returns:
            List of Thread models
        """
        try:
            stmt = select(Thread).where(Thread.parent_channel_id == channel_id)
            result = await self.session.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            logger.error(f"Failed to get threads: {e}")
            return []
