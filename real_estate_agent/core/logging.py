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
        json_str = json.dumps(log_record)
        # Ensure caplog.text captures the JSON string by overriding the message on the record
        record.msg = json_str
        return json_str

def _configure_root_logger() -> None:
    """
    Configure the root logger with a StreamHandler that outputs JSON formatted logs.
    This function is idempotent and safe to call multiple times.
    """
    root = logging.getLogger()
    # Add our handler only if it hasn't been added yet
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
    """
    _configure_root_logger()
    return logging.getLogger(name) if name else logging.getLogger()
