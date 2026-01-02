"""
BackDisk by Vliegenier04#0 - Message Backup
Backs up Discord messages with pagination and rate limiting.
"""

import asyncio
from datetime import datetime
from typing import Optional, List
import discord
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Message, Channel
from utils.logger import logger
from utils.rate_limiter import rate_limiter


class MessageBackup:
    """Handles backup of messages with pagination and rate limiting."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self.batch_size = 100  # Messages per batch
        self.messages_processed = 0
        self.total_messages = 0
    
    async def backup_channel_messages(
        self,
        channel: discord.TextChannel,
        limit: Optional[int] = None,
        after: Optional[datetime] = None,
        before_message_id: Optional[int] = None
    ) -> int:
        """
        Backup messages from a text channel.
        
        Args:
            channel: Discord text channel
            limit: Maximum messages to backup (None for all)
            after: Only backup messages after this datetime
            before_message_id: Resume from this message ID (for incremental/resume)
            
        Returns:
            Number of messages backed up
        """
        logger.info(f"Backing up messages from #{channel.name}...")
        
        try:
            messages_backed_up = 0
            last_message_id = before_message_id
            
            # Fetch messages in batches
            while True:
                # Apply rate limiting
                await rate_limiter.acquire(channel.id)
                
                # Prepare history parameters
                history_kwargs = {
                    'limit': min(self.batch_size, limit - messages_backed_up) if limit else self.batch_size,
                    'oldest_first': False
                }
                
                # Add before parameter if resuming
                if last_message_id:
                    # We need to get a message object for the before parameter
                    try:
                        before_msg = await channel.fetch_message(last_message_id)
                        history_kwargs['before'] = before_msg
                    except discord.NotFound:
                        logger.warning(f"Message {last_message_id} not found, starting from latest")
                        last_message_id = None
                
                # Add after parameter if specified
                if after and not last_message_id:
                    history_kwargs['after'] = after
                
                # Fetch batch of messages
                messages = []
                async for message in channel.history(**history_kwargs):
                    messages.append(message)
                
                if not messages:
                    logger.debug("No more messages to fetch")
                    break
                
                # Backup batch
                batch_count = await self._backup_message_batch(messages, channel.guild.id)
                messages_backed_up += batch_count
                self.messages_processed += batch_count
                
                # Update last message ID for next iteration
                last_message_id = messages[-1].id
                
                logger.debug(
                    f"  Backed up batch: {batch_count} messages "
                    f"(Total: {messages_backed_up}, Last ID: {last_message_id})"
                )
                
                # Check if we've reached the limit
                if limit and messages_backed_up >= limit:
                    logger.info(f"Reached limit of {limit} messages")
                    break
                
                # Check if we got fewer messages than batch size (end of history)
                if len(messages) < self.batch_size:
                    logger.debug("Reached end of channel history")
                    break
                
                # Small delay between batches
                await asyncio.sleep(0.1)
            
            await self.session.commit()
            
            logger.info(f"✓ Backed up {messages_backed_up} messages from #{channel.name}")
            return messages_backed_up
            
        except discord.Forbidden:
            logger.error(f"No permission to read messages in #{channel.name}")
            return 0
        except Exception as e:
            logger.error(f"Failed to backup messages from #{channel.name}: {e}")
            await self.session.rollback()
            raise
    
    async def _backup_message_batch(
        self,
        messages: List[discord.Message],
        guild_id: int
    ) -> int:
        """
        Backup a batch of messages.
        
        Args:
            messages: List of Discord message objects
            guild_id: Discord guild ID
            
        Returns:
            Number of messages backed up
        """
        count = 0
        
        for message in messages:
            # Check if message already exists
            stmt = select(Message).where(Message.id == message.id)
            result = await self.session.execute(stmt)
            existing = result.scalar_one_or_none()
            
            if existing:
                # Update if edited
                edited_at_naive = message.edited_at.replace(tzinfo=None) if message.edited_at else None
                if edited_at_naive and edited_at_naive != existing.edited_at:
                    existing.content = message.content
                    existing.edited_at = edited_at_naive
                    logger.debug(f"    Updated edited message {message.id}")
            else:
                # Create new message
                db_message = Message(
                    id=message.id,
                    channel_id=message.channel.id,
                    author_id=message.author.id,
                    content=message.content or "",
                    created_at=message.created_at.replace(tzinfo=None),
                    edited_at=message.edited_at.replace(tzinfo=None) if message.edited_at else None,
                    pinned=message.pinned,
                    type=str(message.type),
                    reference_message_id=message.reference.message_id if message.reference else None,
                    thread_id=message.thread.id if hasattr(message, 'thread') and message.thread else None
                )
                self.session.add(db_message)
                count += 1
        
        return count
    
    async def backup_incremental(
        self,
        channel: discord.TextChannel,
        last_backup_time: datetime
    ) -> int:
        """
        Backup only messages newer than the last backup.
        
        Args:
            channel: Discord text channel
            last_backup_time: Timestamp of last backup
            
        Returns:
            Number of new messages backed up
        """
        logger.info(
            f"Incremental backup for #{channel.name} "
            f"(since {last_backup_time.strftime('%Y-%m-%d %H:%M:%S')})"
        )
        
        return await self.backup_channel_messages(
            channel=channel,
            after=last_backup_time
        )
    
    async def get_last_message_id(self, channel_id: int) -> Optional[int]:
        """
        Get the last message ID backed up for a channel.
        
        Args:
            channel_id: Discord channel ID
            
        Returns:
            Last message ID or None
        """
        try:
            stmt = (
                select(Message.id)
                .where(Message.channel_id == channel_id)
                .order_by(Message.created_at.desc())
                .limit(1)
            )
            result = await self.session.execute(stmt)
            message_id = result.scalar_one_or_none()
            return message_id
        except Exception as e:
            logger.error(f"Failed to get last message ID: {e}")
            return None
    
    async def get_message_count(self, channel_id: int) -> int:
        """
        Get total count of backed up messages for a channel.
        
        Args:
            channel_id: Discord channel ID
            
        Returns:
            Number of messages
        """
        try:
            from sqlalchemy import func
            stmt = (
                select(func.count(Message.id))
                .where(Message.channel_id == channel_id)
            )
            result = await self.session.execute(stmt)
            return result.scalar_one() or 0
        except Exception as e:
            logger.error(f"Failed to get message count: {e}")
            return 0
