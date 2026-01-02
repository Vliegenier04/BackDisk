"""
BackDisk by Vliegenier04#0 - Rate Limiter
Handles Discord API rate limiting with token bucket algorithm.
"""

import asyncio
import time
from typing import Dict, Optional
from collections import deque

from config import config


class RateLimiter:
    """
    Rate limiter using token bucket algorithm for Discord API requests.
    Respects global and per-channel rate limits.
    """
    
    def __init__(self, requests_per_second: int = None):
        """
        Initialize rate limiter.
        
        Args:
            requests_per_second: Maximum requests per second (default from config)
        """
        self.requests_per_second = requests_per_second or config.REQUESTS_PER_SECOND
        self.min_interval = 1.0 / self.requests_per_second
        
        # Global rate limiting
        self.last_request_time: float = 0
        self.request_times: deque = deque(maxlen=self.requests_per_second)
        
        # Per-channel rate limiting (5 req/s per channel)
        self.channel_limiters: Dict[int, deque] = {}
        self.channel_min_interval = 0.2  # 5 req/s
        
        # Lock for thread safety
        self.lock = asyncio.Lock()
    
    async def acquire(self, channel_id: Optional[int] = None) -> None:
        """
        Acquire permission to make a request. Blocks if rate limit would be exceeded.
        
        Args:
            channel_id: Optional channel ID for per-channel rate limiting
        """
        async with self.lock:
            now = time.time()
            
            # Global rate limiting
            if self.request_times:
                # Calculate time since oldest request in window
                time_since_oldest = now - self.request_times[0]
                
                if len(self.request_times) >= self.requests_per_second:
                    # Window is full, wait until oldest request expires
                    wait_time = 1.0 - time_since_oldest
                    if wait_time > 0:
                        await asyncio.sleep(wait_time)
                        now = time.time()
            
            # Ensure minimum interval between requests
            time_since_last = now - self.last_request_time
            if time_since_last < self.min_interval:
                wait_time = self.min_interval - time_since_last
                await asyncio.sleep(wait_time)
                now = time.time()
            
            # Per-channel rate limiting
            if channel_id is not None:
                if channel_id not in self.channel_limiters:
                    self.channel_limiters[channel_id] = deque(maxlen=5)
                
                channel_times = self.channel_limiters[channel_id]
                if channel_times and len(channel_times) >= 5:
                    time_since_oldest_channel = now - channel_times[0]
                    if time_since_oldest_channel < 1.0:
                        wait_time = 1.0 - time_since_oldest_channel
                        await asyncio.sleep(wait_time)
                        now = time.time()
                
                channel_times.append(now)
            
            # Record request
            self.request_times.append(now)
            self.last_request_time = now
    
    async def handle_rate_limit(self, retry_after: float) -> None:
        """
        Handle a 429 rate limit response from Discord.
        
        Args:
            retry_after: Seconds to wait before retrying (from Discord response)
        """
        wait_time = retry_after + 0.1  # Add small buffer
        await asyncio.sleep(wait_time)
    
    def reset(self) -> None:
        """Reset all rate limit tracking."""
        self.request_times.clear()
        self.channel_limiters.clear()
        self.last_request_time = 0


# Create global rate limiter instance
rate_limiter = RateLimiter()
