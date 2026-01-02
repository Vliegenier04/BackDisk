"""
BackDisk by Vliegenier04#0 - Member Backup
Backs up Discord server members and their roles.
"""

from typing import List
import discord
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import Member, MemberRole
from utils.logger import logger


class MemberBackup:
    """Handles backup of server members."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def backup_members(self, guild: discord.Guild) -> int:
        """
        Backup all members from a guild.
        
        Args:
            guild: Discord guild object
            
        Returns:
            Number of members backed up
        """
        logger.info(f"Backing up members for {guild.name}...")
        
        try:
            # Delete existing members for this server (full refresh)
            delete_stmt = delete(Member).where(Member.server_id == guild.id)
            await self.session.execute(delete_stmt)
            
            # Delete existing member roles
            delete_roles_stmt = delete(MemberRole).where(MemberRole.server_id == guild.id)
            await self.session.execute(delete_roles_stmt)
            
            # Backup all members
            member_count = 0
            for member in guild.members:
                await self._backup_single_member(guild.id, member)
                member_count += 1
                
                # Commit in batches to avoid memory issues
                if member_count % 100 == 0:
                    await self.session.commit()
                    logger.debug(f"  Processed {member_count} members...")
            
            await self.session.commit()
            
            logger.info(f"✓ Backed up {member_count} members")
            return member_count
            
        except Exception as e:
            logger.error(f"Failed to backup members: {e}")
            await self.session.rollback()
            raise
    
    async def _backup_single_member(self, guild_id: int, member: discord.Member) -> None:
        """
        Backup a single member and their roles.
        
        Args:
            guild_id: Discord guild ID
            member: Discord member object
        """
        # Backup member
        joined_at = member.joined_at or member.created_at
        premium_since = member.premium_since.replace(tzinfo=None) if member.premium_since else None
        
        db_member = Member(
            user_id=member.id,
            server_id=guild_id,
            username=member.name,
            discriminator=member.discriminator if member.discriminator != "0" else "0000",
            display_name=member.display_name,
            nickname=member.nick,
            avatar_url=member.display_avatar.url,
            joined_at=joined_at.replace(tzinfo=None) if joined_at else None,
            premium_since=premium_since,
            bot=member.bot
        )
        self.session.add(db_member)
        
        # Backup member roles
        for role in member.roles:
            if role.id == guild_id:  # Skip @everyone role
                continue
            
            db_member_role = MemberRole(
                user_id=member.id,
                server_id=guild_id,
                role_id=role.id
            )
            self.session.add(db_member_role)
        
        logger.debug(f"  - Member: {member.name} ({len(member.roles)} roles)")
    
    async def get_members(self, guild_id: int) -> List[Member]:
        """
        Get all members for a guild from database.
        
        Args:
            guild_id: Discord guild ID
            
        Returns:
            List of Member models
        """
        try:
            stmt = select(Member).where(Member.server_id == guild_id)
            result = await self.session.execute(stmt)
            return list(result.scalars().all())
        except Exception as e:
            logger.error(f"Failed to get members: {e}")
            return []
