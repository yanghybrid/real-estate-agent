import asyncio
import time
from typing import Any, Dict, Optional
from core.logger import logger

class RateLimiter:
    """
    A centralized rate limiter to manage request budgets and intervals 
    across different providers.
    """

    def __init__(self):
        # provider_name -> {last_request_time, interval, daily_count, max_daily}
        self._limits: Dict[str, Dict[str, Any]] = {}
        self._lock = asyncio.Lock()

    async def check_and_wait(self, provider_name: str, interval: float, max_daily: int = 300) -> bool:
        """
        Checks if a request can be made for the given provider. 
        If not, waits until the interval has passed.
        Returns True if allowed, False if daily limit exceeded.
        """
        async with self._lock:
            now = time.time()
            
            if provider_name not in self._limits:
                self._limits[provider_name] = {
                    "last_request_time": 0.0,
                    "daily_count": 0,
                    "last_reset_date": now // 86400
                }

            limit = self._limits[provider_name]

            # Reset daily count if it's a new day
            current_day = now // 86400
            if limit["last_reset_date"] != current_day:
                limit["daily_count"] = 0
                limit["last_reset_date"] = current_day

            # Check daily budget
            if limit["daily_count"] >= max_daily:
                logger.warning(f"Daily rate limit exceeded for provider: {provider_name}")
                return False

            # Check interval
            elapsed = now - limit["last_request_time"]
            if elapsed < interval:
                sleep_time = interval - elapsed
                logger.info(f"Rate limiting {provider_name}: sleeping for {sleep_time:.2f}s")
                await asyncio.sleep(sleep_time)

            # Update state
            limit["last_request_time"] = time.time()
            limit["daily_count"] += 1
            return True

    def get_status(self, provider_name: str) -> Dict[str, Any]:
        """Returns the current usage status for a provider."""
        if provider_name not in self._limits:
            return {"daily_count": 0}
        return self._limits[provider_name]

