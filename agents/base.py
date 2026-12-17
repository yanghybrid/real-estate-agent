from abc import ABC, abstractmethod
from typing import Any
from core.logger import logger

class BaseAgent(ABC):
    """Abstract base class for all AI agents in the system."""

    def __init__(self, name: str):
        self.name = name
        logger.info(f"Initialized agent: {self.name}")

    @abstractmethod
    async def run(self, *args, **kwargs) -> Any:
        """The primary execution method for the agent."""
        pass
