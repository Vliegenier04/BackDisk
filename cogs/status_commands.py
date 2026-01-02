"""
BackDisk by Vliegenier04#0 - Status Commands Cog
Provides status and information commands available to all users.
"""

import discord
from discord import app_commands
from discord.ext import commands

from config import config


class StatusCommands(commands.Cog):
    """Status and information commands."""
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
    
    @app_commands.command(name="info", description="Show bot information and statistics")
    async def info(self, interaction: discord.Interaction):
        """Display bot information."""
        embed = discord.Embed(
            title="BackDisk by Vliegenier04#0",
            description="Complete Discord Server Backup Solution",
            color=discord.Color.blue()
        )
        
        embed.add_field(
            name="📊 Statistics",
            value=f"**Servers:** {len(self.bot.guilds)}\n"
                  f"**Latency:** {round(self.bot.latency * 1000)}ms",
            inline=True
        )
        
        embed.add_field(
            name="⚙️ Configuration",
            value=f"**Backup Interval:** {config.BACKUP_INTERVAL_HOURS}h\n"
                  f"**Download Attachments:** {config.DOWNLOAD_ATTACHMENTS}",
            inline=True
        )
        
        embed.add_field(
            name="🔧 Commands",
            value="**/backup** - Manage backups (Admin)\n"
                  "**/schedule** - Set backup schedule (Admin)\n"
                  "**/info** - Show this information\n"
                  "**/ping** - Check bot latency",
            inline=False
        )
        
        embed.set_footer(text="BackDisk by Vliegenier04#0 | github.com/Vliegenier04#0")
        embed.set_thumbnail(url=self.bot.user.display_avatar.url)
        
        await interaction.response.send_message(embed=embed)
    
    @app_commands.command(name="ping", description="Check bot latency")
    async def ping(self, interaction: discord.Interaction):
        """Check bot ping."""
        latency = round(self.bot.latency * 1000)
        
        embed = discord.Embed(
            title="🏓 Pong!",
            description=f"Bot latency: **{latency}ms**",
            color=discord.Color.green()
        )
        
        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot):
    """Load the cog."""
    await bot.add_cog(StatusCommands(bot))
