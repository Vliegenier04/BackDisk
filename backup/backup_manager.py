"""
BackDisk by Vliegenier04#0 - Backup Manager
Orchestrates all backup operations for a Discord server.
"""

import asyncio
from datetime import datetime
from typing import Optional, Dict, Any, Callable
import discord
from sqlalchemy.ext.asyncio import AsyncSession

from database import db
from database.models import BackupLog
from backup.checkpoint_manager import CheckpointManager
from backup.server_backup import ServerBackup
from backup.role_backup import RoleBackup
from backup.member_backup import MemberBackup
from backup.channel_backup import ChannelBackup
from backup.message_backup import MessageBackup
from backup.attachment_backup import AttachmentBackup
from backup.thread_backup import ThreadBackup
from backup.emoji_backup import EmojiBackup
from utils.logger import logger


class BackupManager:
    """Manages complete server backup operations."""
    
    def __init__(self):
        self.active_backups: Dict[int, 'BackupOperation'] = {}
    
    async def start_backup(
        self,
        guild: discord.Guild,
        backup_type: str = "full",
        progress_callback: Optional[Callable] = None
    ) -> int:
        """
        Start a backup operation for a guild.
        
        Args:
            guild: Discord guild to backup
            backup_type: "full" or "incremental"
            progress_callback: Optional callback for progress updates
            
        Returns:
            Backup log ID
        """
        # Check if backup already running
        if guild.id in self.active_backups:
            raise RuntimeError(f"Backup already running for guild {guild.id}")
        
        logger.info("=" * 60)
        logger.info(f"Starting {backup_type} backup for: {guild.name}")
        logger.info("=" * 60)
        
        # Create backup operation
        operation = BackupOperation(guild, backup_type, progress_callback)
        self.active_backups[guild.id] = operation
        
        try:
            backup_log_id = await operation.run()
            return backup_log_id
        finally:
            # Remove from active backups
            if guild.id in self.active_backups:
                del self.active_backups[guild.id]
    
    def get_backup_status(self, guild_id: int) -> Optional[Dict[str, Any]]:
        """
        Get status of active backup.
        
        Args:
            guild_id: Discord guild ID
            
        Returns:
            Status dictionary or None if no active backup
        """
        if guild_id not in self.active_backups:
            return None
        
        operation = self.active_backups[guild_id]
        return operation.get_status()
    
    async def stop_backup(self, guild_id: int) -> bool:
        """
        Stop an active backup.
        
        Args:
            guild_id: Discord guild ID
            
        Returns:
            True if stopped, False if no active backup
        """
        if guild_id not in self.active_backups:
            return False
        
        operation = self.active_backups[guild_id]
        operation.stop()
        return True


class BackupOperation:
    """Represents a single backup operation."""
    
    def __init__(
        self,
        guild: discord.Guild,
        backup_type: str,
        progress_callback: Optional[Callable] = None
    ):
        self.guild = guild
        self.backup_type = backup_type
        self.progress_callback = progress_callback
        
        self.backup_log_id: Optional[int] = None
        self.status = "initializing"
        self.current_phase = ""
        self.messages_backed_up = 0
        self.channels_processed = 0
        self.total_channels = 0
        self.stopped = False
        self.start_time = datetime.utcnow()
    
    async def run(self) -> int:
        """
        Execute the backup operation.
        
        Returns:
            Backup log ID
        """
        async with db.get_session() as session:
            try:
                # Initialize components
                server_backup = ServerBackup(session)
                role_backup = RoleBackup(session)
                member_backup = MemberBackup(session)
                channel_backup = ChannelBackup(session)
                message_backup = MessageBackup(session)
                attachment_backup = AttachmentBackup(session)
                thread_backup = ThreadBackup(session)
                emoji_backup = EmojiBackup(session)
                
                # Phase 1: Server Metadata (MUST be first - creates the server record)
                await self._update_progress("Backing up server metadata...")
                await server_backup.backup_server(self.guild)
                await session.commit()
                
                # Create backup log (after server exists)
                backup_log = BackupLog(
                    server_id=self.guild.id,
                    backup_type=self.backup_type,
                    started_at=self.start_time,
                    status="running",
                    messages_backed_up=0
                )
                session.add(backup_log)
                await session.commit()
                await session.refresh(backup_log)
                
                self.backup_log_id = backup_log.id
                logger.info(f"Created backup log ID: {backup_log.id}")
                
                # Initialize checkpoint manager
                checkpoint_mgr = CheckpointManager(session, backup_log.id)
                
                # Phase 2: Roles
                await self._update_progress("Backing up roles...")
                await role_backup.backup_roles(self.guild)
                
                # Phase 3: Members
                await self._update_progress("Backing up members...")
                await member_backup.backup_members(self.guild)
                
                # Phase 4: Channels
                await self._update_progress("Backing up channels...")
                await channel_backup.backup_channels(self.guild)
                
                # Phase 5: Emojis
                await self._update_progress("Backing up emojis...")
                await emoji_backup.backup_emojis(self.guild)
                
                # Phase 6: Threads
                await self._update_progress("Backing up threads...")
                await thread_backup.backup_threads(self.guild)
                
                # Phase 7: Messages
                await self._backup_messages(
                    session,
                    message_backup,
                    attachment_backup,
                    checkpoint_mgr
                )
                
                # Complete backup
                backup_log.status = "completed"
                backup_log.completed_at = datetime.utcnow()
                backup_log.messages_backed_up = self.messages_backed_up
                await session.commit()
                
                duration = (datetime.utcnow() - self.start_time).total_seconds()
                logger.info("=" * 60)
                logger.info(f"✓ Backup completed successfully!")
                logger.info(f"  - Duration: {duration:.1f}s")
                logger.info(f"  - Messages: {self.messages_backed_up}")
                logger.info(f"  - Channels: {self.channels_processed}")
                logger.info("=" * 60)
                
                self.status = "completed"
                return backup_log.id
                
            except Exception as e:
                logger.error(f"Backup failed: {e}", exc_info=True)
                
                # Mark backup as failed
                if self.backup_log_id:
                    backup_log.status = "failed"
                    backup_log.error_message = str(e)
                    backup_log.completed_at = datetime.utcnow()
                    await session.commit()
                
                self.status = "failed"
                raise
    
    async def _backup_messages(
        self,
        session: AsyncSession,
        message_backup: MessageBackup,
        attachment_backup: AttachmentBackup,
        checkpoint_mgr: CheckpointManager
    ) -> None:
        """Backup messages from all text channels."""
        # Get text channels
        text_channels = [
            ch for ch in self.guild.channels
            if isinstance(ch, discord.TextChannel)
        ]
        
        self.total_channels = len(text_channels)
        logger.info(f"Found {self.total_channels} text channels to backup")
        
        for idx, channel in enumerate(text_channels, 1):
            if self.stopped:
                logger.warning("Backup stopped by user")
                break
            
            await self._update_progress(
                f"Backing up messages from #{channel.name} ({idx}/{self.total_channels})..."
            )
            
            try:
                # Check for checkpoint
                last_message_id = await checkpoint_mgr.get_checkpoint(channel.id)
                
                # Backup messages
                count = await message_backup.backup_channel_messages(
                    channel,
                    before_message_id=last_message_id
                )
                
                self.messages_backed_up += count
                self.channels_processed += 1
                
                # Save checkpoint
                if count > 0:
                    # Get last message ID for checkpoint
                    last_id = await message_backup.get_last_message_id(channel.id)
                    if last_id:
                        await checkpoint_mgr.save_checkpoint(
                            channel.id,
                            last_id,
                            count
                        )
                
                # Update backup log progress
                await checkpoint_mgr.update_backup_progress(self.messages_backed_up)
                
            except discord.Forbidden:
                logger.warning(f"No permission to access #{channel.name}, skipping")
            except Exception as e:
                logger.error(f"Error backing up #{channel.name}: {e}")
                # Continue with next channel
    
    async def _update_progress(self, message: str) -> None:
        """Update progress status."""
        self.current_phase = message
        logger.info(message)
        
        if self.progress_callback:
            try:
                await self.progress_callback(self.get_status())
            except Exception as e:
                logger.error(f"Progress callback error: {e}")
    
    def get_status(self) -> Dict[str, Any]:
        """Get current backup status."""
        duration = (datetime.utcnow() - self.start_time).total_seconds()
        
        return {
            "backup_log_id": self.backup_log_id,
            "status": self.status,
            "current_phase": self.current_phase,
            "messages_backed_up": self.messages_backed_up,
            "channels_processed": self.channels_processed,
            "total_channels": self.total_channels,
            "duration_seconds": duration,
            "backup_type": self.backup_type
        }
    
    def stop(self) -> None:
        """Stop the backup operation."""
        logger.warning("Stopping backup...")
        self.stopped = True
        self.status = "stopped"


# Global backup manager instance
backup_manager = BackupManager()
