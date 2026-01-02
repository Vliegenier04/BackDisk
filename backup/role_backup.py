"""
BackDisk by Vliegenier04#0 - Role Backup
Backs up Discord server roles.
"""

from typing import List
import discord
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Role
from utils.logger import logger


class RoleBackup:
    """Handles backup of server roles."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def backup_roles(self, guild: discord.Guild) -> int:
        """
        Backup all roles from a guild.
        
        Args:
            guild: Discord guild object
            
        Returns:
            Number of roles backed up
        """
        logger.info(f"Backing up roles for {guild.name}...")
        
        try:
            # Delete existing roles for this server (full refresh)
            delete_stmt = delete(Role).where(Role.server_id == guild.id)
            await self.session.execute(delete_stmt)
            
            # Backup all roles
            role_count = 0
            for role in guild.roles:
                await self._backup_single_role(guild.id, role)
                role_count += 1
            
            await self.session.commit()
            
            logger.info(f"✓ Backed up {role_count} roles")
            return role_count
            
        except Exception as e:
            logger.error(f"Failed to backup roles: {e}")
            await self.session.rollback()
            raise
    
    async def _backup_single_role(self, guild_id: int, role: discord.Role) -> None:
        """
        Backup a single role.
        
        Args:
            guild_id: Discord guild ID
            role: Discord role object
        """
        db_role = Role(
            id=role.id,
            server_id=guild_id,
            name=role.name,
            color=role.color.value,
            position=role.position,
            permissions=role.permissions.value,
            mentionable=role.mentionable,
            hoist=role.hoist,
            created_at=role.created_at.replace(tzinfo=None)
        )
        self.session.add(db_role)
        
        logger.debug(f"  - Role: {role.name} (Position: {role.position})")
    
    async def get_roles(self, guild_id: int) -> List[Role]:
        """
        Get all roles for a guild from database.
        
        Args:
            guild_id: Discord guild ID
            
        Returns:
            List of Role models
        """
        try:
            stmt = select(Role).where(Role.server_id == guild_id).order_by(Role.position)
            result = await self.session.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            logger.error(f"Failed to get roles: {e}")
            return []
