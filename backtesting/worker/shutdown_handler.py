import signal
from typing import Callable, Optional

class GracefulShutdownHandler:
    """
    Registers SIGINT/SIGTERM handlers that invoke a user‑supplied callback.
    The callback should perform any necessary cleanup (closing producers,
    consumers, database connections, etc.).
    """

    def __init__(self, on_shutdown: Callable[[], None]):
        self._on_shutdown = on_shutdown
        self._register_handlers()

    def _handle_signal(self, signum: int, frame) -> None:
        from core.logging import get_logger

        logger = get_logger(__name__)
        logger.info(f"Received signal {signum}. Initiating graceful shutdown.")
        try:
            self._on_shutdown()
        finally:
            # Ensure the process exits after cleanup.
            exit(0)

    def _register_handlers(self) -> None:
        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)
