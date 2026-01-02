"""
BackDisk by Vliegenier04#0 - Scheduler
Manages scheduled automatic backups using APScheduler.
"""

from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from config import config
from utils.logger import logger


class BackupScheduler:
    """Manages scheduled backup tasks."""
    
    def __init__(self):
        self.scheduler = AsyncIOScheduler()
        self.job_id = "automatic_backup"
        self.enabled = False
    
    def start(self):
        """Start the scheduler."""
        if not self.scheduler.running:
            self.scheduler.start()
            logger.info("✓ Scheduler started")
    
    def shutdown(self):
        """Shutdown the scheduler."""
        if self.scheduler.running:
            self.scheduler.shutdown()
            logger.info("Scheduler shut down")
    
    def schedule_backup(self, interval_hours: int, guild_id: int, backup_func):
        """
        Schedule automatic backups.
        
        Args:
            interval_hours: Backup interval in hours
            guild_id: Discord guild ID
            backup_func: Async function to call for backup
        """
        # Remove existing job if any
        self.unschedule_backup(guild_id)
        
        if interval_hours <= 0:
            logger.info(f"Automatic backups disabled for guild {guild_id}")
            return
        
        # Create job ID for this guild
        job_id = f"backup_guild_{guild_id}"
        
        # Add new job
        self.scheduler.add_job(
            backup_func,
            trigger=IntervalTrigger(hours=interval_hours),
            id=job_id,
            name=f"Automatic backup for guild {guild_id}",
            replace_existing=True
        )
        
        self.enabled = True
        logger.info(
            f"✓ Scheduled automatic backup every {interval_hours} hours "
            f"for guild {guild_id}"
        )
    
    def unschedule_backup(self, guild_id: int):
        """
        Remove scheduled backup for a guild.
        
        Args:
            guild_id: Discord guild ID
        """
        job_id = f"backup_guild_{guild_id}"
        
        try:
            self.scheduler.remove_job(job_id)
            logger.info(f"Removed scheduled backup for guild {guild_id}")
        except Exception:
            # Job doesn't exist, that's fine
            pass
    
    def get_next_run_time(self, guild_id: int) -> datetime:
        """
        Get next scheduled run time for a guild.
        
        Args:
            guild_id: Discord guild ID
            
        Returns:
            Next run time or None
        """
        job_id = f"backup_guild_{guild_id}"
        
        try:
            job = self.scheduler.get_job(job_id)
            if job:
                return job.next_run_time
        except Exception:
            pass
        
        return None


# Global scheduler instance
scheduler = BackupScheduler()
