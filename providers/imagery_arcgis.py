import asyncio
from typing import Any

import httpx

from core.logger import logger
from providers.base import BaseProvider, ProviderMetadata


class ArcGISImageryProvider(BaseProvider):
    """
    Provider for retrieving aerial imagery from ArcGIS ImageServer.
    Uses the exportImage endpoint to fetch specific bounding boxes.
    """

    def __init__(self, metadata: ProviderMetadata, year: int | None = None):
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
        except httpx.HTTPError as e:
            logger.error(f"Connection to ArcGIS ImageServer failed: {e}")
            return False

    async def get_status(self) -> dict[str, Any]:
        is_valid = await self.validate_connection()
        return {"status": "online" if is_valid else "offline", "provider": self.name}

    async def fetch_image(
        self, bbox: tuple[float, float, float, float], size: tuple[int, int], year: int
    ) -> bytes | None:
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

        async with httpx.AsyncClient(timeout=30.0) as client:
            for attempt in range(3):
                try:
                    response = await client.get(self.export_url, params=params)
                    response.raise_for_status()
                    return response.content
                except httpx.HTTPStatusError as exc:
                    if (
                        exc.response.status_code < 500
                        and exc.response.status_code not in (408, 429)
                    ):
                        raise
                    if attempt == 2:
                        raise
                except httpx.TransportError:
                    if attempt == 2:
                        raise
                await asyncio.sleep(2**attempt)
