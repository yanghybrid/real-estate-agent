"""Compatibility import for the shared worker."""

from core.reliability.heartbeat_service import *
from core.reliability.heartbeat_service import HeartbeatService as HeartbeatManager  # noqa: F401
