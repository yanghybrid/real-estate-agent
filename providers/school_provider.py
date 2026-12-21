from providers.base import BaseProvider, ProviderMetadata
from core.logger import logger

class SchoolProvider(BaseProvider):
    """
    Simple implementation of a school data provider.
    """

    async def validate_connection(self) -> bool:
        """Always succeeds for the mock provider."""
        logger.debug(f"Validating connection for {self.name}")
        return True

    async def get_status(self) -> dict:
        """Return a minimal status dictionary."""
        logger.debug(f"Getting status for {self.name}")
        return {"status": "ok", "provider_type": self.provider_type}
