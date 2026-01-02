"""
BackDisk by Vliegenier04#0 - Checkpoint Manager
Manages backup progress checkpoints for resuming interrupted backups.
"""

from datetime import datetime
from typing import Optional, Dict, Any
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import BackupLog, BackupCheckpoint
from utils.logger import logger


class CheckpointManager:
    """Manages backup checkpoints for resumable backups."""
    
    def __init__(self, session: AsyncSession, backup_log_id: int):
        """
        Initialize checkpoint manager.
        
        Args:
            session: Database session
            backup_log_id: ID of the current backup log entry
        """
        self.session = session
        self.backup_log_id = backup_log_id
        self.checkpoints: Dict[int, int] = {}  # channel_id -> last_message_id
    
    async def save_checkpoint(
        self,
        channel_id: int,
        last_message_id: int,
        messages_processed: int
    ) -> None:
        """
        Save a checkpoint for a channel.
        
        Args:
            channel_id: Discord channel ID
            last_message_id: Last message ID that was processed
            messages_processed: Number of messages processed in this batch
        """
        try:
            # Check if checkpoint exists
            stmt = select(BackupCheckpoint).where(
                BackupCheckpoint.backup_log_id == self.backup_log_id,
                BackupCheckpoint.channel_id == channel_id
            )
            result = await self.session.execute(stmt)
            checkpoint = result.scalar_one_or_none()
            
            if checkpoint:
                # Update existing checkpoint
                checkpoint.last_message_id = last_message_id
                checkpoint.messages_processed += messages_processed
                checkpoint.timestamp = datetime.utcnow()
            else:
                # Create new checkpoint
                checkpoint = BackupCheckpoint(
                    backup_log_id=self.backup_log_id,
                    channel_id=channel_id,
                    last_message_id=last_message_id,
                    messages_processed=messages_processed,
                    timestamp=datetime.utcnow()
                )
                self.session.add(checkpoint)
            
            await self.session.commit()
            self.checkpoints[channel_id] = last_message_id
            
            logger.debug(
                f"Checkpoint saved: Channel {channel_id}, "
                f"Message {last_message_id}, "
                f"Processed {messages_processed}"
            )
        except Exception as e:
            logger.error(f"Failed to save checkpoint: {e}")
            await self.session.rollback()
            raise
    
    async def get_checkpoint(self, channel_id: int) -> Optional[int]:
        """
        Get the last checkpoint for a channel.
        
        Args:
            channel_id: Discord channel ID
            
        Returns:
            Last message ID processed, or None if no checkpoint exists
        """
        try:
            stmt = select(BackupCheckpoint).where(
                BackupCheckpoint.backup_log_id == self.backup_log_id,
                BackupCheckpoint.channel_id == channel_id
            )
            result = await self.session.execute(stmt)
            checkpoint = result.scalar_one_or_none()
            
            if checkpoint:
                self.checkpoints[channel_id] = checkpoint.last_message_id
                return checkpoint.last_message_id
            return None
        except Exception as e:
            logger.error(f"Failed to get checkpoint: {e}")
            return None
    
    async def get_all_checkpoints(self) -> Dict[int, int]:
        """
        Get all checkpoints for the current backup.
        
        Returns:
            Dictionary of channel_id -> last_message_id
        """
        try:
            stmt = select(BackupCheckpoint).where(
                BackupCheckpoint.backup_log_id == self.backup_log_id
            )
            result = await self.session.execute(stmt)
            checkpoints = result.scalars().all()
            
            checkpoint_dict = {
                cp.channel_id: cp.last_message_id
                for cp in checkpoints
            }
            self.checkpoints.update(checkpoint_dict)
            return checkpoint_dict
        except Exception as e:
            logger.error(f"Failed to get checkpoints: {e}")
            return {}
    
    async def update_backup_progress(
        self,
        messages_backed_up: int,
        checkpoint_data: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Update the backup log with current progress.
        
        Args:
            messages_backed_up: Total messages backed up so far
            checkpoint_data: Optional additional checkpoint data (JSON)
        """
        try:
            stmt = (
                update(BackupLog)
                .where(BackupLog.id == self.backup_log_id)
                .values(
                    messages_backed_up=messages_backed_up,
                    checkpoint_data=checkpoint_data
                )
            )
            await self.session.execute(stmt)
            await self.session.commit()
        except Exception as e:
            logger.error(f"Failed to update backup progress: {e}")
            await self.session.rollback()
    
    async def clear_checkpoints(self) -> None:
        """Clear all checkpoints for the current backup."""
        try:
            stmt = select(BackupCheckpoint).where(
                BackupCheckpoint.backup_log_id == self.backup_log_id
            )
            result = await self.session.execute(stmt)
            checkpoints = result.scalars().all()
            
            for checkpoint in checkpoints:
                await self.session.delete(checkpoint)
            
            await self.session.commit()
            self.checkpoints.clear()
            logger.info(f"Cleared all checkpoints for backup {self.backup_log_id}")
        except Exception as e:
            logger.error(f"Failed to clear checkpoints: {e}")
            await self.session.rollback()
