"""
BackDisk by Vliegenier04#0 - Scheduled Tasks
Defines scheduled backup tasks.
"""

import discord
from typing import Optional

from backup.backup_manager import backup_manager
from utils.logger import logger


async def scheduled_backup_task(guild: discord.Guild) -> None:
    """
    Scheduled backup task for a guild.
    
    Args:
        guild: Discord guild to backup
    """
    logger.info(f"Running scheduled backup for {guild.name}")
    
    try:
        await backup_manager.start_backup(
            guild=guild,
            backup_type="incremental"  # Use incremental for scheduled backups
        )
        logger.info(f"✓ Scheduled backup completed for {guild.name}")
    except Exception as e:
        logger.error(f"Scheduled backup failed for {guild.name}: {e}")
