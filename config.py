"""
BackDisk by Vliegenier04#0 - Configuration Management
Loads and validates environment variables and application settings.
"""

import os
from typing import Optional
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Config:
    """Application configuration loaded from environment variables."""
    
    # Discord Configuration
    DISCORD_TOKEN: str = os.getenv("DISCORD_TOKEN", "")
    BOT_ERROR_CHANNEL_ID: Optional[int] = int(os.getenv("BOT_ERROR_CHANNEL_ID", "0")) or None
    
    # Database Configuration
    DB_HOST: str = os.getenv("DB_HOST", "localhost")
    DB_PORT: int = int(os.getenv("DB_PORT", "5432"))
    DB_NAME: str = os.getenv("DB_NAME", "discord_backup")
    DB_USER: str = os.getenv("DB_USER", "discord_bot")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "")
    
    # Backup Settings
    BACKUP_INTERVAL_HOURS: int = int(os.getenv("BACKUP_INTERVAL_HOURS", "24"))
    DOWNLOAD_ATTACHMENTS: bool = os.getenv("DOWNLOAD_ATTACHMENTS", "false").lower() == "true"
    MAX_ATTACHMENT_SIZE_MB: int = int(os.getenv("MAX_ATTACHMENT_SIZE_MB", "100"))
    CONCURRENT_CHANNELS: int = int(os.getenv("CONCURRENT_CHANNELS", "3"))
    
    # Rate Limiting
    REQUESTS_PER_SECOND: int = int(os.getenv("REQUESTS_PER_SECOND", "45"))
    
    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    
    # Paths
    ATTACHMENTS_DIR: str = "attachments"
    LOGS_DIR: str = "logs"
    
    @classmethod
    def get_database_url(cls) -> str:
        """Generate SQLAlchemy database URL."""
        return f"postgresql://{cls.DB_USER}:{cls.DB_PASSWORD}@{cls.DB_HOST}:{cls.DB_PORT}/{cls.DB_NAME}"
    
    @classmethod
    def validate(cls) -> None:
        """Validate required configuration values."""
        if not cls.DISCORD_TOKEN:
            raise ValueError("DISCORD_TOKEN is required in environment variables")
        if not cls.DB_PASSWORD:
            raise ValueError("DB_PASSWORD is required in environment variables")
        
        print("✓ Configuration validated successfully")
        print(f"  - Database: {cls.DB_HOST}:{cls.DB_PORT}/{cls.DB_NAME}")
        print(f"  - Backup interval: {cls.BACKUP_INTERVAL_HOURS} hours")
        print(f"  - Download attachments: {cls.DOWNLOAD_ATTACHMENTS}")
        print(f"  - Rate limit: {cls.REQUESTS_PER_SECOND} req/s")
        print(f"  - Error channel: {cls.BOT_ERROR_CHANNEL_ID or 'Not configured'}")


# Create singleton instance
config = Config()
