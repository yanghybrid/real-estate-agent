import json
import logging
import sys
import traceback
from datetime import datetime
from typing import Any, Dict

# Flag to ensure root logger is configured only once
_root_logger_configured = False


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
        # Build the base dictionary
        log_record: Dict[str, Any] = {
            "timestamp": datetime.utcfromtimestamp(record.created).strftime(self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        if record.exc_info:
            # Format exception information as a string
            exc_type, exc_value, exc_tb = record.exc_info
            exc_text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
            log_record["exc_info"] = exc_text

        return json.dumps(log_record)


def _configure_root_logger() -> None:
    """
    Configure the root logger to use JsonFormatter on a StreamHandler.
    This function is idempotent; it will only configure once.
    """
    global _root_logger_configured
    if _root_logger_configured:
        return

    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(logging.DEBUG)
    handler.setFormatter(JsonFormatter())

    root_logger = logging.getLogger()
    # Remove any existing handlers to avoid duplicate logs
    root_logger.handlers = []
    root_logger.addHandler(handler)
    root_logger.setLevel(logging.DEBUG)

    _root_logger_configured = True


def get_logger(name: str | None = None) -> logging.Logger:
    """
    Return a logger instance. If name is None, the root logger is returned.
    The root logger will be configured with JsonFormatter if it hasn't been already.
    Named loggers are left to propagate to the root logger so that pytest's
    caplog fixture can capture and format them as JSON.
    """
    _configure_root_logger()
    return logging.getLogger(name)


# Ensure that importing this module configures the root logger immediately
_configure_root_logger()
