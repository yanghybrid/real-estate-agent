from typing import ClassVar

from core.logger import logger
from providers.base import BaseProvider


class ProviderRegistry:
    """Singleton registry to manage and retrieve all data providers."""

    _instance = None
    _providers: ClassVar[dict[str, BaseProvider]] = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def register(self, provider: BaseProvider) -> None:
        """Registers a new provider instance."""
        if provider.name in self._providers:
            logger.warning(
                f"Provider '{provider.name}' is already registered. Overwriting."
            )

        self._providers[provider.name] = provider
        logger.info(f"Registered provider: {provider.name} [{provider.provider_type}]")

    def get(self, name: str) -> BaseProvider | None:
        """Retrieves a provider by its unique name."""
        return self._providers.get(name)

    def get_by_type(self, provider_type: str) -> dict[str, BaseProvider]:
        """Retrieves all providers of a specific type (e.g., 'gis')."""
        return {
            name: p
            for name, p in self._providers.items()
            if p.provider_type == provider_type
        }

    def list_all(self) -> list[str]:
        """Returns a list of all registered provider names."""
        return list(self._providers.keys())

    def clear(self) -> None:
        """Clears the registry (useful for testing)."""
        self._providers.clear()


# Global singleton instance
registry = ProviderRegistry()
