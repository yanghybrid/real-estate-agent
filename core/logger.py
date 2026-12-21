import logging

# Configure the root logger once at module import.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s [%(name)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

def get_logger(name: str | None = None) -> logging.Logger:
    """
    Return a configured logger instance.

    Parameters
    ----------
    name : str | None, optional
        Name of the logger. If ``None`` the root logger is returned.
    """
    return logging.getLogger(name)

# Convenience module‑level logger for quick access
logger = get_logger(__name__)
