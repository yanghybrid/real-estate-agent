import signal
from typing import Callable


class GracefulShutdownHandler:
    """
    Registers SIGINT/SIGTERM handlers that invoke a user‑supplied callback.
    The callback should perform any necessary cleanup (closing producers,
    consumers, database connections, etc.).
    """

    def __init__(self, on_shutdown: Callable[[], None]) -> None:
        """
        Parameters
        ----------
        on_shutdown : callable
            Function to call when a termination signal is received.
        """
        self.on_shutdown = on_shutdown
        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)

    def _handle_signal(self, signum: int, frame) -> None:
        """Internal handler that forwards to the user callback."""
        self.on_shutdown()
