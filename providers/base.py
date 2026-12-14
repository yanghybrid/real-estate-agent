from abc import ABC, abstractmethod
from pydantic import BaseModel, Field
from typing import Any, Dict, Optional
from core.logger import logger

class ProviderMetadata(BaseModel):
    """Metadata describing a data provider's capabilities and constraints."""
    name: str
    provider_type: str  # e.g., 'gis', 'imagery', 'school'
    base_url: Optional[str] = None
    permissions: Dict[str, Any] = Field(default_factory=dict)
    description: Optional[str] = None

class BaseProvider(ABC):
    """Abstract base class for all data providers."""
    
    def __init__(self, metadata: ProviderMetadata):
        self.metadata = metadata

    @property
    def name(self) -> str:
        return self.metadata.name

    @property
    def provider_type(self) -> str:
        return self.metadata.provider_type

    @abstractmethod
    async def validate_connection(self) -> bool:
        """Verifies that the provider is reachable and authorized for use."""
        pass

    @abstractmethod
    async def get_status(self) -> Dict[str, Any]:
        """Returns current operational status of the provider."""
        pass
