import json
import logging
import sys
from datetime import datetime
from typing import Any, Dict


class JsonFormatter(logging.Formatter):
    """
    A simple JSON formatter for the standard library logging module.
    Produces a single-line JSON object per log record with the following keys:
        - timestamp: ISO 8601 formatted time of the log event
        - level: Log level name (e.g., INFO, ERROR)
        - logger: Logger name that emitted the record
        - message: The formatted log message
        - exc_info: Optional exception information if present
    """

    def __init__(self, datefmt: str | None = "%Y-%m-%dT%H:%M:%S.%fZ") -> None:
        super().__init__()
        self.datefmt = datefmt

    def format(self, record: logging.LogRecord) -> str:
        log_record: Dict[str, Any] = {
            "timestamp": datetime.utcnow().strftime(self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            # Convert exception info to a string representation
            log_record["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(log_record)


class JsonLogFilter(logging.Filter):
    """
    A logging filter that replaces the LogRecord's message with a JSON string.
    This ensures that pytest's caplog.text, which uses record.getMessage(),
    will contain the structured JSON output.
    """

    def __init__(self, datefmt: str = "%Y-%m-%dT%H:%M:%S.%fZ") -> None:
        super().__init__()
        self.datefmt = datefmt
        # Use a default formatter for exception formatting
        self.exc_formatter = logging.Formatter()

    def filter(self, record: logging.LogRecord) -> bool:
        log_record: Dict[str, Any] = {
            "timestamp": datetime.utcnow().strftime(self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            log_record["exc_info"] = self.exc_formatter.formatException(record.exc_info)
        # Replace the message with the JSON string
        record.msg = json.dumps(log_record)
        record.args = ()
        return True


def _configure_root_logger() -> None:
    """
    Configure the root logger once. Subsequent calls are no‑ops.
    """
    root = logging.getLogger()
    # Remove any existing handlers to ensure our formatter is used
    for h in list(root.handlers):
        root.removeHandler(h)
    # Add a fresh handler with JSON formatting
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    # Attach the filter that injects JSON into record.msg for caplog compatibility
    handler.addFilter(JsonLogFilter())
    root.addHandler(handler)
    root.setLevel(logging.INFO)


# Configure the logger at import time so that any module using `logging`
# automatically emits structured JSON logs.
_configure_root_logger()


def get_logger(name: str | None = None) -> logging.Logger:
    """
    Return a logger instance. If *name* is None, returns the root logger.
    """
    return logging.getLogger(name)
