import logging
import json
from datetime import datetime

class JsonFormatter(logging.Formatter):
    """
    Formatter that outputs log records as a single-line JSON object.
    Fields:
        - timestamp: ISO 8601 UTC time of the event
        - level: Log level name (e.g., INFO, ERROR)
        - logger: Logger name that emitted the record
        - message: The formatted log message
        - exc_info: Optional exception traceback as a string
    """
    def __init__(self, datefmt: str = "%Y-%m-%dT%H:%M:%S.%fZ") -> None:
        super().__init__()
        self.datefmt = datefmt

    def format(self, record: logging.LogRecord) -> str:
        log_record = {
            "timestamp": datetime.utcfromtimestamp(record.created).strftime(self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            exc_text = self.formatException(record.exc_info)
            log_record["exc_info"] = exc_text
        return json.dumps(log_record)

def _configure_logger(logger: logging.Logger) -> None:
    """
    Attach a JSON formatter to the given logger if it does not already have one.
    This ensures that every logger used in tests emits JSON formatted logs.
    """
    # Avoid adding multiple handlers with the same formatter
    if any(isinstance(h, logging.StreamHandler) and isinstance(h.formatter, JsonFormatter)
           for h in logger.handlers):
        return

    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    # Prevent propagation to the root logger so that only this formatter is used
    logger.propagate = False

def get_logger(name: str | None = None) -> logging.Logger:
    """
    Returns a logger instance. The first call configures the requested
    logger with JSON formatting so that all loggers share the same output format.
    """
    logger_obj = logging.getLogger(name)
    _configure_logger(logger_obj)
    return logger_obj

# Global logger instance used by other modules
logger: logging.Logger = get_logger()
