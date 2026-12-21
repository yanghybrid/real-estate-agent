import time
import asyncio
from functools import wraps
from typing import Callable, Any, Awaitable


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
    ) -> None:
        """
        Parameters
        ----------
        max_retries : int, optional
            Number of retry attempts after the first failure. Defaults to 3.
        initial_delay : float, optional
            Initial delay in seconds before the first retry. Defaults to 1.0.
        backoff_factor : float, optional
            Multiplicative factor applied to the delay after each attempt. Defaults to 2.0.
        """
        self.max_retries = max_retries
        self.initial_delay = initial_delay
        self.backoff_factor = backoff_factor

    def retry(self, func: Callable) -> Callable:
        """
        Decorator that applies retry logic to a function.

        The wrapped function is called synchronously or asynchronously. If it raises an exception,
        the decorator will wait for ``initial_delay`` seconds and then retry.
        Each subsequent failure multiplies the delay by ``backoff_factor`` until
        ``max_retries`` attempts have been made. After the final attempt, the
        original exception is re‑raised.

        Returns
        -------
        Callable
            The wrapped function with retry logic applied.
        """
        @wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            delay = self.initial_delay
            for attempt in range(self.max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except Exception as exc:
                    if attempt == self.max_retries:
                        raise
                    await asyncio.sleep(delay)
                    delay *= self.backoff_factor

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            delay = self.initial_delay
            for attempt in range(self.max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as exc:
                    if attempt == self.max_retries:
                        raise
                    time.sleep(delay)
                    delay *= self.backoff_factor

        # Detect whether the wrapped function is a coroutine
        if asyncio.iscoroutinefunction(func):
            return async_wrapper  # type: ignore[return-value]
        else:
            return sync_wrapper  # type: ignore[return-value]
