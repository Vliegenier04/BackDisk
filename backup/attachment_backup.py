"""
BackDisk by Vliegenier04#0 - Attachment Backup
Backs up message attachments.
"""

import os
import aiohttp
from pathlib import Path
from typing import List
import discord
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Attachment, Message
from config import config
from utils.logger import logger


class AttachmentBackup:
    """Handles backup of message attachments."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self.download_enabled = config.DOWNLOAD_ATTACHMENTS
        self.max_size_mb = config.MAX_ATTACHMENT_SIZE_MB
        self.attachments_dir = Path(config.ATTACHMENTS_DIR)
    
    async def backup_message_attachments(
        self,
        message: discord.Message,
        guild_id: int
    ) -> int:
        """
        Backup attachments from a message.
        
        Args:
            message: Discord message object
            guild_id: Discord guild ID
            
        Returns:
            Number of attachments backed up
        """
        if not message.attachments:
            return 0
        
        count = 0
        for attachment in message.attachments:
            try:
                await self._backup_single_attachment(message.id, attachment, guild_id)
                count += 1
            except Exception as e:
                logger.error(f"Failed to backup attachment {attachment.id}: {e}")
        
        return count
    
    async def _backup_single_attachment(
        self,
        message_id: int,
        attachment: discord.Attachment,
        guild_id: int
    ) -> None:
        """
        Backup a single attachment.
        
        Args:
            message_id: Discord message ID
            attachment: Discord attachment object
            guild_id: Discord guild ID
        """
        # Check if attachment already exists
        stmt = select(Attachment).where(Attachment.id == attachment.id)
        result = await self.session.execute(stmt)
        existing = result.scalar_one_or_none()
        
        if existing:
            logger.debug(f"Attachment {attachment.id} already exists")
            return
        
        # Determine if we should download
        local_path = None
        size_mb = attachment.size / (1024 * 1024)
        
        if self.download_enabled and size_mb <= self.max_size_mb:
            local_path = await self._download_attachment(attachment, guild_id, message_id)
        
        # Create database entry
        db_attachment = Attachment(
            id=attachment.id,
            message_id=message_id,
            filename=attachment.filename,
            url=attachment.url,
            proxy_url=attachment.proxy_url,
            size=attachment.size,
            content_type=attachment.content_type,
            local_path=local_path,
            width=attachment.width,
            height=attachment.height
        )
        self.session.add(db_attachment)
        
        logger.debug(
            f"  Attachment: {attachment.filename} "
            f"({size_mb:.2f}MB, Downloaded: {local_path is not None})"
        )
    
    async def _download_attachment(
        self,
        attachment: discord.Attachment,
        guild_id: int,
        message_id: int
    ) -> str:
        """
        Download an attachment to local storage.
        
        Args:
            attachment: Discord attachment object
            guild_id: Discord guild ID
            message_id: Discord message ID
            
        Returns:
            Local file path relative to attachments directory
        """
        # Create directory structure: attachments/{guild_id}/{message_id}/
        attachment_dir = self.attachments_dir / str(guild_id) / str(message_id)
        attachment_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate safe filename
        filename = attachment.filename
        file_path = attachment_dir / filename
        
        # Download file
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(attachment.url) as response:
                    if response.status == 200:
                        with open(file_path, 'wb') as f:
                            f.write(await response.read())
                        
                        # Return relative path
                        relative_path = f"{guild_id}/{message_id}/{filename}"
                        logger.debug(f"    Downloaded to {relative_path}")
                        return relative_path
                    else:
                        logger.warning(
                            f"Failed to download attachment: HTTP {response.status}"
                        )
                        return None
        except Exception as e:
            logger.error(f"Error downloading attachment: {e}")
            return None
    
    async def get_attachments(self, message_id: int) -> List[Attachment]:
        """
        Get all attachments for a message.
        
        Args:
            message_id: Discord message ID
            
        Returns:
            List of Attachment models
        """
        try:
            stmt = select(Attachment).where(Attachment.message_id == message_id)
            result = await self.session.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            logger.error(f"Failed to get attachments: {e}")
            return []
