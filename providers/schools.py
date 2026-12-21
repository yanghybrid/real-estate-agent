from typing import Any

import geopandas as gpd

from core.logger import logger
from providers.base import BaseProvider, ProviderMetadata


class SchoolDataProvider(BaseProvider):
    """
    Provider for fetching and parsing school boundary polygons.
    """

    def __init__(self, metadata: ProviderMetadata, config: dict[str, Any]):
        super().__init__(metadata)
        self.config = config

    async def validate_connection(self) -> bool:
        # Implement connection validation logic if needed
        return bool(self.config.get("boundary_file_path"))

    async def get_status(self) -> dict[str, Any]:
        # Return provider status information
        return {
            "status": "active" if await self.validate_connection() else "unconfigured"
        }

    async def fetch_school_boundaries(self) -> gpd.GeoDataFrame:
        """
        Fetch school boundary polygons from the configured data source.
        """
        boundary_path = self.config.get("boundary_file_path")

        if boundary_path:
            try:
                logger.info(f"Loading school boundaries from {boundary_path}")
                return gpd.read_file(boundary_path)
            except Exception as e:
                logger.error(
                    f"Failed to load school boundaries from {boundary_path}: {e}"
                )
                raise

        raise ValueError("Configure boundary_file_path")

    async def assign_schools_to_parcels(
        self, parcels_gdf: gpd.GeoDataFrame
    ) -> gpd.GeoDataFrame:
        """
        Assign schools to parcels based on spatial joins.
        """
        school_boundaries = await self.fetch_school_boundaries()
        # Perform a spatial join to assign schools to parcels
        result = gpd.sjoin(
            parcels_gdf, school_boundaries, how="left", predicate="intersects"
        )
        return result
