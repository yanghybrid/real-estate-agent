"""Share the structured logging configuration across both import paths."""

from real_estate_agent.core.logging import JsonFormatter, get_logger

logger = get_logger("real_estate_agent")
__all__ = ["JsonFormatter", "get_logger", "logger"]
