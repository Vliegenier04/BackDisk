"""
BackDisk by Vliegenier04#0 - Server Backup
Backs up Discord server metadata.
"""

from datetime import datetime
from typing import Optional
import discord
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Server
from utils.logger import logger


class ServerBackup:
    """Handles backup of server metadata."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def backup_server(self, guild: discord.Guild) -> Server:
        """
        Backup server metadata to database.
        
        Args:
            guild: Discord guild object
            
        Returns:
            Server database model
        """
        logger.info(f"Backing up server: {guild.name} (ID: {guild.id})")
        
        try:
            # Check if server exists
            stmt = select(Server).where(Server.id == guild.id)
            result = await self.session.execute(stmt)
            server = result.scalar_one_or_none()
            
            # Prepare server data
            icon_url = guild.icon.url if guild.icon else None
            banner_url = guild.banner.url if guild.banner else None
            
            if server:
                # Update existing server
                server.name = guild.name
                server.icon_url = icon_url
                server.banner_url = banner_url
                server.description = guild.description
                server.owner_id = guild.owner_id
                server.member_count = guild.member_count
                server.last_backup_at = datetime.utcnow()
                server.backup_version += 1
                
                logger.info(f"Updated existing server record (version {server.backup_version})")
            else:
                # Create new server
                server = Server(
                    id=guild.id,
                    name=guild.name,
                    icon_url=icon_url,
                    banner_url=banner_url,
                    description=guild.description,
                    owner_id=guild.owner_id,
                    created_at=guild.created_at.replace(tzinfo=None),  # Remove timezone info
                    member_count=guild.member_count,
                    last_backup_at=datetime.utcnow(),
                    backup_version=1
                )
                self.session.add(server)
                
                logger.info("Created new server record")
            
            await self.session.commit()
            
            logger.info(
                f"✓ Server backup complete: {guild.name}\n"
                f"  - Members: {guild.member_count}\n"
                f"  - Owner: {guild.owner_id}\n"
                f"  - Created: {guild.created_at}"
            )
            
            return server
            
        except Exception as e:
            logger.error(f"Failed to backup server {guild.name}: {e}")
            await self.session.rollback()
            raise
    
    async def get_server(self, guild_id: int) -> Optional[Server]:
        """
        Get server from database.
        
        Args:
            guild_id: Discord guild ID
            
        Returns:
            Server model or None
        """
        try:
            stmt = select(Server).where(Server.id == guild_id)
            result = await self.session.execute(stmt)
            return result.scalar_one_or_none()
        except Exception as e:
            logger.error(f"Failed to get server {guild_id}: {e}")
            return None
