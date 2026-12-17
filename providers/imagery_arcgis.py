import httpx
from typing import Dict, Any, Optional, Tuple
from providers.base import BaseProvider, ProviderMetadata
from core.logger import logger

class ArcGISImageryProvider(BaseProvider):
    """
    Provider for retrieving aerial imagery from ArcGIS ImageServer.
    Uses the exportImage endpoint to fetch specific bounding boxes.
    """

    def __init__(self, metadata: ProviderMetadata, year: Optional[int] = None):
        super().__init__(metadata)
        # We expect base_url to be the ImageServer URL (e.g., .../ImageServer)
        self.year = year
        self.export_url = f"{self.metadata.base_url}/exportImage"

    async def validate_connection(self) -> bool:
        """Verifies that the ImageServer is reachable."""
        logger.info(f"Validating connection to {self.metadata.base_url}")
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(f"{self.metadata.base_url}?f=json")
                response.raise_for_status()
                return True
        except Exception as e:
            logger.error(f"Connection to ArcGIS ImageServer failed: {e}")
            return False

    async def get_status(self) -> Dict[str, Any]:
        is_valid = await self.validate_connection()
        return {"status": "online" if is_valid else "offline", "provider": self.name}

    async def fetch_image(
        self, 
        bbox: Tuple[float, float, float, float], 
        size: Tuple[int, int], 
        year: int
    ) -> Optional[bytes]:
        """
        Fetches an image for a specific bounding box and size.
        bbox: (min_x, min_y, max_x, max_y)
        size: (width, height)
        """
        if self.year is not None and year != self.year:
            raise ValueError(f"Imagery service is for {self.year}, requested {year}")
        min_x, min_y, max_x, max_y = bbox
        width, height = size

        params = {
            "bbox": f"{min_x},{min_y},{max_x},{max_y}",
            "size": f"{width},{height}",
            "format": "jpg",
            "f": "image",
            "bboxSR": 4326,
            "imageSR": 3857,
            "adjustAspectRatio": "true",
        }

        logger.info(f"Fetching imagery for bbox {bbox} at size {size}")

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(self.export_url, params=params)
                response.raise_for_status()
                return response.content
        except Exception as e:
            logger.error(f"Failed to fetch imagery from ArcGIS: {e}")
            return None
