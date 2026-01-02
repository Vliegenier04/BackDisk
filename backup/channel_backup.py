"""
BackDisk by Vliegenier04#0 - Channel Backup
Backs up Discord channels and categories.
"""

from typing import List
import discord
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Channel
from utils.logger import logger


class ChannelBackup:
    """Handles backup of server channels."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def backup_channels(self, guild: discord.Guild) -> int:
        """
        Backup all channels from a guild.
        
        Args:
            guild: Discord guild object
            
        Returns:
            Number of channels backed up
        """
        logger.info(f"Backing up channels for {guild.name}...")
        
        try:
            # Delete existing channels for this server (full refresh)
            delete_stmt = delete(Channel).where(Channel.server_id == guild.id)
            await self.session.execute(delete_stmt)
            
            # Backup all channels
            channel_count = 0
            for channel in guild.channels:
                await self._backup_single_channel(guild.id, channel)
                channel_count += 1
            
            # Also backup threads
            for thread in guild.threads:
                await self._backup_single_channel(guild.id, thread, is_thread=True)
                channel_count += 1
            
            await self.session.commit()
            
            logger.info(f"✓ Backed up {channel_count} channels/threads")
            return channel_count
            
        except Exception as e:
            logger.error(f"Failed to backup channels: {e}")
            await self.session.rollback()
            raise
    
    async def _backup_single_channel(
        self,
        guild_id: int,
        channel: discord.abc.GuildChannel,
        is_thread: bool = False
    ) -> None:
        """
        Backup a single channel.
        
        Args:
            guild_id: Discord guild ID
            channel: Discord channel object
            is_thread: Whether this is a thread
        """
        # Determine channel type
        if isinstance(channel, discord.TextChannel):
            channel_type = "text"
        elif isinstance(channel, discord.VoiceChannel):
            channel_type = "voice"
        elif isinstance(channel, discord.CategoryChannel):
            channel_type = "category"
        elif isinstance(channel, discord.ForumChannel):
            channel_type = "forum"
        elif isinstance(channel, discord.StageChannel):
            channel_type = "stage"
        elif isinstance(channel, discord.Thread):
            channel_type = "thread"
        else:
            channel_type = "unknown"
        
        # Get category ID if applicable
        category_id = None
        if hasattr(channel, 'category') and channel.category:
            category_id = channel.category.id
        
        # Get topic if applicable
        topic = None
        if hasattr(channel, 'topic'):
            topic = channel.topic
        
        # Get NSFW flag if applicable
        nsfw = False
        if hasattr(channel, 'nsfw'):
            nsfw = channel.nsfw
        
        # Get slowmode delay if applicable
        slowmode_delay = 0
        if hasattr(channel, 'slowmode_delay'):
            slowmode_delay = channel.slowmode_delay
        
        db_channel = Channel(
            id=channel.id,
            server_id=guild_id,
            name=channel.name,
            type=channel_type,
            position=channel.position if hasattr(channel, 'position') else 0,
            category_id=category_id,
            topic=topic,
            nsfw=nsfw,
            slowmode_delay=slowmode_delay,
            created_at=channel.created_at.replace(tzinfo=None),
            archived=False
        )
        self.session.add(db_channel)
        
        logger.debug(f"  - Channel: #{channel.name} ({channel_type})")
    
    async def get_channels(self, guild_id: int) -> List[Channel]:
        """
        Get all channels for a guild from database.
        
        Args:
            guild_id: Discord guild ID
            
        Returns:
            List of Channel models
        """
        try:
            stmt = select(Channel).where(Channel.server_id == guild_id).order_by(Channel.position)
            result = await self.session.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            logger.error(f"Failed to get channels: {e}")
            return []
    
    async def get_text_channels(self, guild_id: int) -> List[Channel]:
        """
        Get only text channels for a guild.
        
        Args:
            guild_id: Discord guild ID
            
        Returns:
            List of text Channel models
        """
        try:
            stmt = (
                select(Channel)
                .where(Channel.server_id == guild_id)
                .where(Channel.type.in_(["text", "forum"]))
                .order_by(Channel.position)
            )
            result = await self.session.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            logger.error(f"Failed to get text channels: {e}")
            return []
