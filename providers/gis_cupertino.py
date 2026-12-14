import asyncio
from typing import Dict, Any, List
from providers.base import BaseProvider, ProviderMetadata
from core.logger import logger

class CupertinoGISProvider(BaseProvider):
    """
    Mock implementation of the Cupertino GIS provider.
    Used for development and testing until real API access is verified.
    """
    
    async def validate_connection(self) -> bool:
        """Simulates checking connection to ArcGIS services."""
        logger.info(f"Validating connection to {self.metadata.base_url}")
        # Simulate network latency
        await asyncio.sleep(0.1)
        return True

    async def get_status(self) -> Dict[str, Any]:
        """Returns the current status of the provider."""
        return {"status": "online", "provider": self.name}

    async def fetch_parcels(self, city: str) -> List[Dict[str, Any]]:
        """
        Mock method to simulate fetching parcel data from ArcGIS.
        In a real implementation, this would perform HTTP requests to the endpoint.
        """
        logger.info(f"Fetching parcels for {city} via mock provider")
        # Simulate network latency
        await asyncio.sleep(0.2)
        
        return [
            {
                "apn": "123-456-789", 
                "address": "123 Main St", 
                "latitude": 37.3288, 
                "longitude": -122.0000,
                "jurisdiction": "Cupertino"
            },
            {
                "apn": "987-654-321", 
                "address": "456 Oak Ave", 
                "latitude": 37.3290, 
                "longitude": -122.0010,
                "jurisdiction": "Cupertino"
            }
        ]
