"""
BackDisk by Vliegenier04#0
Discord Server Backup Bot - Main Entry Point

A comprehensive Discord bot that performs complete server backups to PostgreSQL database,
including all messages, channels, roles, members, attachments, reactions, threads, and server settings.
"""

import asyncio
import sys
from typing import Optional

import discord
from discord.ext import commands

from config import config
from database import db
from scheduler.scheduler import scheduler
from utils.logger import logger
from utils.error_handler import ErrorHandler, set_error_handler


class BackDiskBot(commands.Bot):
    """BackDisk Discord Bot - Complete Server Backup Solution."""
    
    def __init__(self):
        # Configure intents
        intents = discord.Intents.default()
        intents.guilds = True
        intents.members = True
        intents.messages = True
        intents.message_content = True
        intents.reactions = True
        
        super().__init__(
            command_prefix="!",  # Slash commands will be primary
            intents=intents,
            help_command=None,
        )
        
        self.initial_extensions = [
            "cogs.admin_commands",
            "cogs.status_commands",
        ]
    
    async def setup_hook(self):
        """Called when the bot is starting up."""
        logger.info("=" * 60)
        logger.info("BackDisk by Vliegenier04#0 - Starting Up")
        logger.info("=" * 60)
                # Initialize error handler
        error_handler = ErrorHandler(self)
        set_error_handler(error_handler)
                # Initialize database
        logger.info("Initializing database connection...")
        db.initialize()
        
        # Create tables (in production, use Alembic migrations)
        try:
            await db.create_all_tables()
        except Exception as e:
            logger.error(f"Failed to create database tables: {e}")
            logger.info("Continuing anyway - tables may already exist")
        
        # Start scheduler
        logger.info("Starting scheduler...")
        scheduler.start()
        
        # Load cogs
        logger.info("Loading cogs...")
        for extension in self.initial_extensions:
            try:
                await self.load_extension(extension)
                logger.info(f"  ✓ Loaded {extension}")
            except Exception as e:
                logger.error(f"  ✗ Failed to load {extension}: {e}")
        
        # Sync slash commands
        logger.info("Syncing slash commands...")
        try:
            synced = await self.tree.sync()
            logger.info(f"  ✓ Synced {len(synced)} command(s)")
        except Exception as e:
            logger.error(f"  ✗ Failed to sync commands: {e}")
        
        logger.info("Setup complete!")
    
    async def on_ready(self):
        """Called when the bot is fully connected and ready."""
        logger.info("=" * 60)
        logger.info(f"✓ Bot is ready!")
        logger.info(f"  - Logged in as: {self.user.name} (ID: {self.user.id})")
        logger.info(f"  - Connected to {len(self.guilds)} server(s)")
        logger.info(f"  - Latency: {round(self.latency * 1000)}ms")
        logger.info("=" * 60)
        
        # Set bot status
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name="your server | /backup"
            )
        )
    
    async def on_guild_join(self, guild: discord.Guild):
        """Called when the bot joins a new server."""
        logger.info(f"Joined new server: {guild.name} (ID: {guild.id}, Members: {guild.member_count})")
    
    async def on_guild_remove(self, guild: discord.Guild):
        """Called when the bot leaves a server."""
        logger.info(f"Left server: {guild.name} (ID: {guild.id})")
    
    async def on_error(self, event_method: str, *args, **kwargs):
        """Called when an error occurs."""
        logger.error(f"Error in {event_method}", exc_info=sys.exc_info())
    
    async def close(self):
        """Cleanup when bot is shutting down."""
        logger.info("Shutting down BackDisk bot...")
        
        # Shutdown scheduler
        scheduler.shutdown()
        
        # Close database connection
        await db.close()
        
        # Call parent close
        await super().close()
        
        logger.info("Bot shutdown complete")


async def main():
    """Main entry point for the bot."""
    # Validate configuration
    try:
        config.validate()
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        logger.error("Please check your .env file")
        return
    
    # Create and run bot
    bot = BackDiskBot()
    
    try:
        async with bot:
            await bot.start(config.DISCORD_TOKEN)
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
    finally:
        logger.info("Goodbye!")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
