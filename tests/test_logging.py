import json
import logging

import pytest

from real_estate_agent.core.logging import get_logger


def test_structured_log_output(caplog):
    """Ensure that a simple log message is emitted as JSON with expected fields."""
    logger = get_logger("test.logger")
    caplog.set_level(logging.INFO, logger="test.logger")

    logger.info("Hello world")

    # Only one record should be captured
    assert len(caplog.records) == 1
    record = caplog.records[0]

    # The message is written to stdout by the formatter; capture it via caplog.text
    json_output = caplog.text.strip()
    parsed = json.loads(json_output)

    # Verify required keys exist and have correct values
    assert parsed["level"] == "INFO"
    assert parsed["logger"] == "test.logger"
    assert parsed["message"] == "Hello world"

    # Timestamp should be a string in ISO format (basic check)
    assert isinstance(parsed["timestamp"], str) and len(parsed["timestamp"]) > 0


def test_exception_logging(caplog):
    """Verify that exception information is included when logging an error."""
    logger = get_logger("error.logger")
    caplog.set_level(logging.ERROR, logger="error.logger")

    try:
        raise ValueError("boom")
    except Exception as exc:
        logger.exception("An error occurred", exc_info=exc)

    # One record should be captured
    assert len(caplog.records) == 1
    record = caplog.records[0]

    json_output = caplog.text.strip()
    parsed = json.loads(json_output)

    assert parsed["level"] == "ERROR"
    assert parsed["logger"] == "error.logger"
    assert parsed["message"] == "An error occurred"
    # exc_info should be present and contain the exception string
    assert "exc_info" in parsed
    assert "ValueError: boom" in parsed["exc_info"]
