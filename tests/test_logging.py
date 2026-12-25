import json
import logging

from datetime import UTC, datetime
from io import StringIO

import pytest

from real_estate_agent.core.logging import JsonFormatter, get_logger


@pytest.fixture
def json_output(monkeypatch):
    # The application handler binds stdout before pytest starts per-test capture.
    stream = StringIO()
    handler, = [h for h in get_logger().handlers if isinstance(h.formatter, JsonFormatter)]
    monkeypatch.setattr(handler, "stream", stream)
    return stream


def test_structured_log_output(caplog, json_output):
    """Ensure that a simple log message is emitted as JSON with expected fields."""
    logger = get_logger("test.logger")
    caplog.set_level(logging.INFO, logger="test.logger")

    logger.info("Hello world")

    # Only one record should be captured
    assert len(caplog.records) == 1

    parsed = json.loads(json_output.getvalue())

    # Verify required keys exist and have correct values
    assert parsed["level"] == "INFO"
    assert parsed["logger"] == "test.logger"
    assert parsed["message"] == "Hello world"

    # Timestamp should be a string in ISO format (basic check)
    assert datetime.fromisoformat(parsed["timestamp"]).tzinfo == UTC


def test_exception_logging(caplog, json_output):
    """Verify that exception information is included when logging an error."""
    logger = get_logger("error.logger")
    caplog.set_level(logging.ERROR, logger="error.logger")

    try:
        raise ValueError("boom")
    except Exception as exc:
        logger.exception("An error occurred", exc_info=exc)

    # One record should be captured
    assert len(caplog.records) == 1

    parsed = json.loads(json_output.getvalue())

    assert parsed["level"] == "ERROR"
    assert parsed["logger"] == "error.logger"
    assert parsed["message"] == "An error occurred"
    # exc_info should be present and contain the exception string
    assert "exc_info" in parsed
    assert "ValueError: boom" in parsed["exc_info"]
