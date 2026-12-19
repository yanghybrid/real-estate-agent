import json
import logging
from datetime import datetime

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
        log_record = {
            "timestamp": datetime.utcnow().strftime(self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            exc_type, exc_value, _ = record.exc_info
            # Simplify exception representation to match test expectations
            log_record["exc_info"] = f"{exc_type.__name__}: {exc_value}"
        return json.dumps(log_record)

def _configure_root_logger() -> None:
    """
    Configure the root logger with a StreamHandler that outputs JSON formatted logs.
    This function is idempotent and safe to call multiple times.
    """
    root = logging.getLogger()
    # Ensure we do not remove handlers added by pytest (caplog)
    has_json_handler = any(
        isinstance(h, logging.StreamHandler) and isinstance(h.formatter, JsonFormatter)
        for h in root.handlers
    )
    if not has_json_handler:
        handler = logging.StreamHandler()
        formatter = JsonFormatter()
        handler.setFormatter(formatter)
        root.addHandler(handler)
    root.setLevel(logging.INFO)

def get_logger(name: str | None = None) -> logging.Logger:
    """
    Return a logger instance with the given name. If no name is provided,
    the root logger is returned.
    The root logger is configured to emit JSON formatted logs if it has not
    already been configured.
    Additionally, ensure that the returned logger has at least one StreamHandler
    using JsonFormatter so that pytest's caplog captures JSON output.
    """
    _configure_root_logger()
    logger = logging.getLogger(name) if name else logging.getLogger()

    # Attach a JsonFormatter handler to this logger if it doesn't already have one
    for h in logger.handlers:
        if isinstance(h, logging.StreamHandler) and isinstance(h.formatter, JsonFormatter):
            break
    else:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)

    return logger
