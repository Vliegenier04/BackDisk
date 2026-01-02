"""
BackDisk by Vliegenier04#0 - Admin Commands Cog
Provides administrator commands for backup management.
"""

import asyncio
from datetime import datetime
from typing import Literal

import discord
from discord import app_commands
from discord.ext import commands
from sqlalchemy import select, desc

from database import db
from database.models import BackupLog, Server
from backup.backup_manager import backup_manager
from scheduler.scheduler import scheduler
from scheduler.tasks import scheduled_backup_task
from utils.logger import logger


class AdminCommands(commands.Cog):
    """Admin-only commands for backup control."""
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
    
    @app_commands.command(name="backup", description="Manage server backups")
    @app_commands.describe(
        action="Action to perform",
        backup_type="Type of backup (full or incremental)"
    )
    @app_commands.checks.has_permissions(administrator=True)
    async def backup(
        self,
        interaction: discord.Interaction,
        action: Literal["start", "stop", "status", "history", "resume"],
        backup_type: Literal["full", "incremental"] = "full"
    ):
        """Main backup command with subactions."""
        await interaction.response.defer(thinking=True)
        
        if action == "start":
            await self._start_backup(interaction, backup_type)
        elif action == "stop":
            await self._stop_backup(interaction)
        elif action == "status":
            await self._backup_status(interaction)
        elif action == "history":
            await self._backup_history(interaction)
        elif action == "resume":
            await self._resume_backup(interaction)
    
    async def _start_backup(self, interaction: discord.Interaction, backup_type: str):
        """Start a new backup."""
        # Check if backup already running
        status = backup_manager.get_backup_status(interaction.guild.id)
        if status:
            embed = discord.Embed(
                title="⚠️ Backup Already Running",
                description="A backup is already in progress for this server.",
                color=discord.Color.orange()
            )
            embed.add_field(
                name="Current Progress",
                value=f"{status['channels_processed']}/{status['total_channels']} channels\n"
                      f"{status['messages_backed_up']} messages",
                inline=False
            )
            embed.set_footer(text="BackDisk by Vliegenier04#0")
            await interaction.followup.send(embed=embed, ephemeral=True)
            return
        
        # Send initial response
        embed = discord.Embed(
            title="🔄 Backup Started",
            description=f"Starting {backup_type} backup of **{interaction.guild.name}**",
            color=discord.Color.blue()
        )
        embed.add_field(name="Server ID", value=str(interaction.guild.id), inline=True)
        embed.add_field(name="Backup Type", value=backup_type.capitalize(), inline=True)
        embed.add_field(name="Status", value="Initializing...", inline=False)
        embed.set_footer(text="BackDisk by Vliegenier04#0")
        
        await interaction.followup.send(embed=embed)
        
        # Start backup in background
        logger.info(f"Backup started by {interaction.user} for guild {interaction.guild.id}")
        
        async def run_backup():
            try:
                backup_log_id = await backup_manager.start_backup(
                    guild=interaction.guild,
                    backup_type=backup_type
                )
                
                # Send completion message
                completion_embed = discord.Embed(
                    title="✅ Backup Complete",
                    description=f"Successfully backed up **{interaction.guild.name}**",
                    color=discord.Color.green()
                )
                completion_embed.add_field(
                    name="Backup ID",
                    value=str(backup_log_id),
                    inline=True
                )
                completion_embed.set_footer(text="BackDisk by Vliegenier04#0")
                
                await interaction.followup.send(embed=completion_embed)
                
            except Exception as e:
                logger.error(f"Backup failed: {e}")
                error_embed = discord.Embed(
                    title="❌ Backup Failed",
                    description=f"An error occurred during backup:\n```{str(e)}```",
                    color=discord.Color.red()
                )
                error_embed.set_footer(text="BackDisk by Vliegenier04#0")
                await interaction.followup.send(embed=error_embed)
        
        # Run backup asynchronously
        asyncio.create_task(run_backup())
    
    async def _stop_backup(self, interaction: discord.Interaction):
        """Stop a running backup."""
        stopped = await backup_manager.stop_backup(interaction.guild.id)
        
        if stopped:
            embed = discord.Embed(
                title="⏹️ Backup Stopped",
                description="Active backup operation has been stopped.",
                color=discord.Color.orange()
            )
            logger.info(f"Backup stopped by {interaction.user} for guild {interaction.guild.id}")
        else:
            embed = discord.Embed(
                title="ℹ️ No Active Backup",
                description="There is no active backup running for this server.",
                color=discord.Color.blue()
            )
        
        embed.set_footer(text="BackDisk by Vliegenier04#0")
        await interaction.followup.send(embed=embed)
    
    async def _backup_status(self, interaction: discord.Interaction):
        """Show backup status."""
        # Check for active backup
        status = backup_manager.get_backup_status(interaction.guild.id)
        
        async with db.get_session() as session:
            # Get last backup
            stmt = (
                select(BackupLog)
                .where(BackupLog.server_id == interaction.guild.id)
                .order_by(desc(BackupLog.started_at))
                .limit(1)
            )
            result = await session.execute(stmt)
            last_backup = result.scalar_one_or_none()
            
            # Get next scheduled time
            next_run = scheduler.get_next_run_time(interaction.guild.id)
        
        if status:
            # Active backup
            embed = discord.Embed(
                title="📊 Backup Status - Active",
                description=f"Backup in progress for **{interaction.guild.name}**",
                color=discord.Color.blue()
            )
            embed.add_field(
                name="Progress",
                value=f"{status['channels_processed']}/{status['total_channels']} channels\n"
                      f"{status['messages_backed_up']} messages",
                inline=False
            )
            embed.add_field(
                name="Duration",
                value=f"{status['duration_seconds']:.1f} seconds",
                inline=True
            )
        else:
            # No active backup
            embed = discord.Embed(
                title="📊 Backup Status",
                description=f"Status for **{interaction.guild.name}**",
                color=discord.Color.green()
            )
            embed.add_field(name="Status", value="No active backup", inline=False)
            
            if last_backup:
                last_time = last_backup.completed_at or last_backup.started_at
                embed.add_field(
                    name="Last Backup",
                    value=f"{last_time.strftime('%Y-%m-%d %H:%M:%S')} UTC\n"
                          f"Type: {last_backup.backup_type}\n"
                          f"Status: {last_backup.status}\n"
                          f"Messages: {last_backup.messages_backed_up}",
                    inline=True
                )
            else:
                embed.add_field(name="Last Backup", value="Never", inline=True)
            
            if next_run:
                embed.add_field(
                    name="Next Scheduled",
                    value=next_run.strftime('%Y-%m-%d %H:%M:%S') + " UTC",
                    inline=True
                )
            else:
                embed.add_field(name="Next Scheduled", value="Not scheduled", inline=True)
        
        embed.set_footer(text="BackDisk by Vliegenier04#0")
        await interaction.followup.send(embed=embed)
    
    async def _backup_history(self, interaction: discord.Interaction):
        """Show backup history."""
        async with db.get_session() as session:
            stmt = (
                select(BackupLog)
                .where(BackupLog.server_id == interaction.guild.id)
                .order_by(desc(BackupLog.started_at))
                .limit(10)
            )
            result = await session.execute(stmt)
            backups = result.scalars().all()
        
        embed = discord.Embed(
            title="📜 Backup History",
            description=f"Recent backups for **{interaction.guild.name}**",
            color=discord.Color.purple()
        )
        
        if backups:
            history_text = ""
            for backup in backups:
                status_emoji = {
                    "completed": "✅",
                    "failed": "❌",
                    "running": "🔄",
                    "stopped": "⏹️"
                }.get(backup.status, "❓")
                
                time_str = backup.started_at.strftime('%Y-%m-%d %H:%M')
                history_text += (
                    f"{status_emoji} **{backup.backup_type.capitalize()}** - {time_str}\n"
                    f"   Messages: {backup.messages_backed_up} | ID: {backup.id}\n"
                )
            
            embed.add_field(name="History", value=history_text, inline=False)
        else:
            embed.add_field(name="History", value="No backups recorded yet", inline=False)
        
        embed.set_footer(text="BackDisk by Vliegenier04#0")
        await interaction.followup.send(embed=embed)
    
    async def _resume_backup(self, interaction: discord.Interaction):
        """Resume a stopped backup."""
        # TODO: Implement resume functionality
        embed = discord.Embed(
            title="ℹ️ Feature Not Implemented",
            description="Resume functionality is not yet implemented.",
            color=discord.Color.blue()
        )
        embed.set_footer(text="BackDisk by Vliegenier04#0")
        await interaction.followup.send(embed=embed)
    
    @app_commands.command(name="schedule", description="Configure automatic backup schedule")
    @app_commands.describe(hours="Backup interval in hours (0 to disable)")
    @app_commands.checks.has_permissions(administrator=True)
    async def schedule(self, interaction: discord.Interaction, hours: int):
        """Set backup schedule interval."""
        await interaction.response.defer(thinking=True)
        
        if hours < 0:
            await interaction.followup.send("❌ Hours must be 0 or greater", ephemeral=True)
            return
        
        # Create backup function for this guild
        async def backup_func():
            await scheduled_backup_task(interaction.guild)
        
        # Schedule or unschedule
        scheduler.schedule_backup(hours, interaction.guild.id, backup_func)
        
        if hours == 0:
            embed = discord.Embed(
                title="⏰ Schedule Disabled",
                description="Automatic backups have been disabled",
                color=discord.Color.orange()
            )
        else:
            next_run = scheduler.get_next_run_time(interaction.guild.id)
            next_run_str = next_run.strftime('%Y-%m-%d %H:%M:%S') + " UTC" if next_run else "Unknown"
            
            embed = discord.Embed(
                title="⏰ Schedule Updated",
                description=f"Backups will run every **{hours} hours**",
                color=discord.Color.green()
            )
            embed.add_field(
                name="Next Backup",
                value=next_run_str,
                inline=False
            )
        
        embed.set_footer(text="BackDisk by Vliegenier04#0")
        await interaction.followup.send(embed=embed)
        logger.info(f"Backup schedule set to {hours} hours by {interaction.user}")
    
    @backup.error
    @schedule.error
    async def command_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        """Handle command errors."""
        if isinstance(error, app_commands.MissingPermissions):
            await interaction.response.send_message(
                "❌ You need Administrator permission to use this command",
                ephemeral=True
            )
        else:
            logger.error(f"Command error: {error}")
            await interaction.response.send_message(
                "❌ An error occurred while executing the command",
                ephemeral=True
            )


async def setup(bot: commands.Bot):
    """Load the cog."""
    await bot.add_cog(AdminCommands(bot))
