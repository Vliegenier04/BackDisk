"""
BackDisk by Vliegenier04#0 - Emoji Backup
Backs up custom server emojis.
"""

from typing import List
import discord
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Emoji
from utils.logger import logger


class EmojiBackup:
    """Handles backup of custom server emojis."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def backup_emojis(self, guild: discord.Guild) -> int:
        """
        Backup all custom emojis from a guild.
        
        Args:
            guild: Discord guild object
            
        Returns:
            Number of emojis backed up
        """
        logger.info(f"Backing up emojis for {guild.name}...")
        
        try:
            # Delete existing emojis for this server (full refresh)
            delete_stmt = delete(Emoji).where(Emoji.server_id == guild.id)
            await self.session.execute(delete_stmt)
            
            # Backup all emojis
            emoji_count = 0
            for emoji in guild.emojis:
                await self._backup_single_emoji(guild.id, emoji)
                emoji_count += 1
            
            await self.session.commit()
            
            logger.info(f"✓ Backed up {emoji_count} emojis")
            return emoji_count
            
        except Exception as e:
            logger.error(f"Failed to backup emojis: {e}")
            await self.session.rollback()
            raise
    
    async def _backup_single_emoji(self, guild_id: int, emoji: discord.Emoji) -> None:
        """
        Backup a single emoji.
        
        Args:
            guild_id: Discord guild ID
            emoji: Discord emoji object
        """
        db_emoji = Emoji(
            id=emoji.id,
            server_id=guild_id,
            name=emoji.name,
            animated=emoji.animated,
            url=str(emoji.url),
            local_path=None  # TODO: Implement emoji download if needed
        )
        self.session.add(db_emoji)
        
        logger.debug(f"  - Emoji: :{emoji.name}: (Animated: {emoji.animated})")
    
    async def get_emojis(self, guild_id: int) -> List[Emoji]:
        """
        Get all emojis for a guild from database.
        
        Args:
            guild_id: Discord guild ID
            
        Returns:
            List of Emoji models
        """
        try:
            stmt = select(Emoji).where(Emoji.server_id == guild_id)
            result = await self.session.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            logger.error(f"Failed to get emojis: {e}")
            return []
