"""
BackDisc by Vliegenier04#0 - Error Handler
Handles error reporting to configured error channel.
"""

from typing import Optional
import discord
import traceback

from config import config
from utils.logger import logger


class ErrorHandler:
    """Handles error reporting and notifications."""
    
    def __init__(self, bot: Optional[discord.Client] = None):
        self.bot = bot
        self.error_channel_id = config.BOT_ERROR_CHANNEL_ID
    
    async def report_error(
        self,
        error: Exception,
        context: str = "Unknown",
        guild_id: Optional[int] = None,
        user_id: Optional[int] = None
    ) -> None:
        """
        Report an error to the error channel.
        
        Args:
            error: The exception that occurred
            context: Context/location where error occurred
            guild_id: Optional guild ID where error occurred
            user_id: Optional user ID who triggered the error
        """
        # Log the error
        logger.error(f"Error in {context}: {error}", exc_info=True)
        
        # Send to error channel if configured
        if self.bot and self.error_channel_id:
            try:
                channel = self.bot.get_channel(self.error_channel_id)
                if not channel:
                    channel = await self.bot.fetch_channel(self.error_channel_id)
                
                if channel and isinstance(channel, discord.TextChannel):
                    embed = discord.Embed(
                        title="🚨 Bot Error",
                        description=f"**Context:** {context}",
                        color=discord.Color.red(),
                        timestamp=discord.utils.utcnow()
                    )
                    
                    # Add error details
                    error_msg = str(error)
                    if len(error_msg) > 1024:
                        error_msg = error_msg[:1021] + "..."
                    embed.add_field(name="Error", value=f"```{error_msg}```", inline=False)
                    
                    # Add traceback
                    tb = traceback.format_exc()
                    if len(tb) > 1024:
                        tb = "..." + tb[-1021:]
                    embed.add_field(name="Traceback", value=f"```python\n{tb}```", inline=False)
                    
                    # Add context info
                    if guild_id:
                        embed.add_field(name="Guild ID", value=str(guild_id), inline=True)
                    if user_id:
                        embed.add_field(name="User ID", value=str(user_id), inline=True)
                    
                    embed.set_footer(text="BackDisc Error Handler")
                    
                    await channel.send(embed=embed)
                    logger.info(f"Error reported to channel {self.error_channel_id}")
            except Exception as e:
                logger.error(f"Failed to send error to error channel: {e}")


# Global error handler instance (will be set by bot)
error_handler: Optional[ErrorHandler] = None


def set_error_handler(handler: ErrorHandler) -> None:
    """Set the global error handler instance."""
    global error_handler
    error_handler = handler
