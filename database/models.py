"""
BackDisk by Vliegenier04#0 - Database Models
SQLAlchemy ORM models for all backup data.
"""

from datetime import datetime
from typing import Optional
from sqlalchemy import (
    BigInteger, Integer, String, Text, Boolean, TIMESTAMP,
    ForeignKey, Index, JSON
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all database models."""
    pass


class Server(Base):
    """Discord server (guild) metadata."""
    __tablename__ = "servers"
    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    icon_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    banner_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    owner_id: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP)
    member_count: Mapped[int] = mapped_column(Integer, default=0)
    last_backup_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP, nullable=True)
    backup_version: Mapped[int] = mapped_column(Integer, default=1)
    
    # Relationships
    channels = relationship("Channel", back_populates="server", cascade="all, delete-orphan")
    roles = relationship("Role", back_populates="server", cascade="all, delete-orphan")
    members = relationship("Member", back_populates="server", cascade="all, delete-orphan")
    emojis = relationship("Emoji", back_populates="server", cascade="all, delete-orphan")
    backup_logs = relationship("BackupLog", back_populates="server", cascade="all, delete-orphan")


class Channel(Base):
    """Discord channels (text, voice, categories, forums, etc.)."""
    __tablename__ = "channels"
    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    server_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("servers.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    type: Mapped[str] = mapped_column(String(50))  # text, voice, category, forum, stage
    position: Mapped[int] = mapped_column(Integer)
    category_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    topic: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    nsfw: Mapped[bool] = mapped_column(Boolean, default=False)
    slowmode_delay: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Relationships
    server = relationship("Server", back_populates="channels")
    messages = relationship("Message", back_populates="channel", cascade="all, delete-orphan")
    threads = relationship("Thread", back_populates="parent_channel", cascade="all, delete-orphan")
    checkpoints = relationship("BackupCheckpoint", back_populates="channel", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index("idx_channel_server_id", "server_id"),
    )


class Role(Base):
    """Discord roles with permissions."""
    __tablename__ = "roles"
    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    server_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("servers.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    color: Mapped[int] = mapped_column(Integer)
    position: Mapped[int] = mapped_column(Integer)
    permissions: Mapped[int] = mapped_column(BigInteger)
    mentionable: Mapped[bool] = mapped_column(Boolean, default=False)
    hoist: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP)
    
    # Relationships
    server = relationship("Server", back_populates="roles")
    
    __table_args__ = (
        Index("idx_role_server_id", "server_id"),
    )


class Member(Base):
    """Discord server members."""
    __tablename__ = "members"
    
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    server_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("servers.id", ondelete="CASCADE"), primary_key=True)
    username: Mapped[str] = mapped_column(String(100))
    discriminator: Mapped[str] = mapped_column(String(10))
    display_name: Mapped[str] = mapped_column(String(100))
    nickname: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    avatar_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    joined_at: Mapped[datetime] = mapped_column(TIMESTAMP)
    premium_since: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP, nullable=True)
    bot: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # Relationships
    server = relationship("Server", back_populates="members")
    member_roles = relationship(
        "MemberRole",
        back_populates="member",
        cascade="all, delete-orphan",
        primaryjoin="and_(Member.user_id==MemberRole.user_id, Member.server_id==MemberRole.server_id)"
    )
    
    __table_args__ = (
        Index("idx_member_server_id", "server_id"),
    )


class MemberRole(Base):
    """Association table for member roles."""
    __tablename__ = "member_roles"
    
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("members.user_id", ondelete="CASCADE"), primary_key=True)
    server_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("members.server_id", ondelete="CASCADE"), primary_key=True)
    role_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    
    # Relationships
    member = relationship(
        "Member",
        back_populates="member_roles",
        primaryjoin="and_(Member.user_id==MemberRole.user_id, Member.server_id==MemberRole.server_id)"
    )


class Message(Base):
    """Discord messages."""
    __tablename__ = "messages"
    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    channel_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("channels.id", ondelete="CASCADE"))
    author_id: Mapped[int] = mapped_column(BigInteger)
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP)
    edited_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP, nullable=True)
    pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    type: Mapped[str] = mapped_column(String(50), default="default")
    reference_message_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    thread_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    
    # Relationships
    channel = relationship("Channel", back_populates="messages")
    attachments = relationship("Attachment", back_populates="message", cascade="all, delete-orphan")
    reactions = relationship("Reaction", back_populates="message", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index("idx_message_channel_id", "channel_id"),
        Index("idx_message_author_id", "author_id"),
        Index("idx_message_created_at", "created_at"),
    )


class Attachment(Base):
    """Message attachments (files, images, etc.)."""
    __tablename__ = "attachments"
    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    message_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("messages.id", ondelete="CASCADE"))
    filename: Mapped[str] = mapped_column(String(255))
    url: Mapped[str] = mapped_column(Text)
    proxy_url: Mapped[str] = mapped_column(Text)
    size: Mapped[int] = mapped_column(Integer)
    content_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    local_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    
    # Relationships
    message = relationship("Message", back_populates="attachments")
    
    __table_args__ = (
        Index("idx_attachment_message_id", "message_id"),
    )


class Reaction(Base):
    """Message reactions."""
    __tablename__ = "reactions"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    message_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("messages.id", ondelete="CASCADE"))
    emoji: Mapped[str] = mapped_column(String(255))
    emoji_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    count: Mapped[int] = mapped_column(Integer, default=1)
    
    # Relationships
    message = relationship("Message", back_populates="reactions")
    reaction_users = relationship("ReactionUser", back_populates="reaction", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index("idx_reaction_message_id", "message_id"),
    )


class ReactionUser(Base):
    """Users who reacted to a message."""
    __tablename__ = "reaction_users"
    
    reaction_id: Mapped[int] = mapped_column(Integer, ForeignKey("reactions.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    
    # Relationships
    reaction = relationship("Reaction", back_populates="reaction_users")


class Thread(Base):
    """Discord threads."""
    __tablename__ = "threads"
    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    parent_channel_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("channels.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    owner_id: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    locked: Mapped[bool] = mapped_column(Boolean, default=False)
    auto_archive_duration: Mapped[int] = mapped_column(Integer)
    message_count: Mapped[int] = mapped_column(Integer, default=0)
    
    # Relationships
    parent_channel = relationship("Channel", back_populates="threads")
    
    __table_args__ = (
        Index("idx_thread_parent_channel_id", "parent_channel_id"),
    )


class Emoji(Base):
    """Custom server emojis."""
    __tablename__ = "emojis"
    
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    server_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("servers.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    animated: Mapped[bool] = mapped_column(Boolean, default=False)
    url: Mapped[str] = mapped_column(Text)
    local_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # Relationships
    server = relationship("Server", back_populates="emojis")
    
    __table_args__ = (
        Index("idx_emoji_server_id", "server_id"),
    )


class BackupLog(Base):
    """Backup operation logs."""
    __tablename__ = "backup_logs"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    server_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("servers.id", ondelete="CASCADE"))
    backup_type: Mapped[str] = mapped_column(String(50))  # full, incremental
    started_at: Mapped[datetime] = mapped_column(TIMESTAMP)
    completed_at: Mapped[Optional[datetime]] = mapped_column(TIMESTAMP, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="running")  # running, completed, failed, paused
    messages_backed_up: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    checkpoint_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    
    # Relationships
    server = relationship("Server", back_populates="backup_logs")
    checkpoints = relationship("BackupCheckpoint", back_populates="backup_log", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index("idx_backup_log_server_id", "server_id"),
        Index("idx_backup_log_started_at", "started_at"),
    )


class BackupCheckpoint(Base):
    """Backup progress checkpoints for resuming."""
    __tablename__ = "backup_checkpoints"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    backup_log_id: Mapped[int] = mapped_column(Integer, ForeignKey("backup_logs.id", ondelete="CASCADE"))
    channel_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("channels.id", ondelete="CASCADE"))
    last_message_id: Mapped[int] = mapped_column(BigInteger)
    messages_processed: Mapped[int] = mapped_column(Integer)
    timestamp: Mapped[datetime] = mapped_column(TIMESTAMP, default=datetime.utcnow)
    
    # Relationships
    backup_log = relationship("BackupLog", back_populates="checkpoints")
    channel = relationship("Channel", back_populates="checkpoints")
    
    __table_args__ = (
        Index("idx_checkpoint_backup_log_id", "backup_log_id"),
        Index("idx_checkpoint_channel_id", "channel_id"),
    )
