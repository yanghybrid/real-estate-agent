import asyncio
import time
from functools import wraps
from typing import Any, Awaitable, Callable

class RetryManager:
    """
    Simple retry helper that retries a callable on exception with exponential back‑off.
    Supports both synchronous and asynchronous callables.
    """

    def __init__(
        self,
        max_retries: int = 3,
        initial_delay: float = 1.0,
        backoff_factor: float = 2.0,
        allowed_exceptions: tuple[type[BaseException], ...] = (Exception,),
    ):
        self.max_retries = max_retries
        self.initial_delay = initial_delay
        self.backoff_factor = backoff_factor
        self.allowed_exceptions = allowed_exceptions

    def retry(self, func: Callable) -> Callable:
        """
        Decorator that applies retry logic to a function.
        The wrapped function is called synchronously or asynchronously.
        If it raises an exception, the decorator will wait for ``initial_delay`` seconds
        and then retry. Each subsequent failure multiplies the delay by ``backoff_factor``
        until ``max_retries`` attempts have been made. After the final attempt,
        the original exception is re‑raised.
        """
        @wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            delay = self.initial_delay
            for attempt in range(1, self.max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    if not isinstance(e, self.allowed_exceptions):
                        raise
                    if attempt == self.max_retries:
                        raise
                    await asyncio.sleep(delay)
                    delay *= self.backoff_factor

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            delay = self.initial_delay
            for attempt in range(1, self.max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if not isinstance(e, self.allowed_exceptions):
                        raise
                    if attempt == self.max_retries:
                        raise
                    time.sleep(delay)
                    delay *= self.backoff_factor

        # Return the appropriate wrapper based on whether ``func`` is a coroutine.
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
