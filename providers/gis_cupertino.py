import asyncio
import httpx
from typing import Dict, Any, List
from providers.base import BaseProvider, ProviderMetadata
from core.logger import logger

class CupertinoGISProvider(BaseProvider):
    """
    Real implementation of the Cupertino GIS provider using ArcGIS REST API.
    Targets the Cupertino Parcel MapServer to retrieve property and parcel data.
    """
    
    def __init__(self, metadata: ProviderMetadata):
        super().__init__(metadata)
        # The base_url provided in metadata is the root MapServer URL.
        # We target layer 0 for parcels as per common ArcGIS structures.
        self.parcel_layer_url = f"{self.metadata.base_url}/0/query"

    async def validate_connection(self) -> bool:
        """Verifies that the ArcGIS service is reachable."""
        logger.info(f"Validating connection to {self.metadata.base_url}")
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                # Querying metadata to verify service availability
                response = await client.get(f"{self.metadata.base_url}?f=json")
                response.raise_for_status()
                return True
        except Exception as e:
            logger.error(f"Connection to Cupertino GIS failed: {e}")
            return False

    async def get_status(self) -> Dict[str, Any]:
        """Returns the current status of the provider."""
        is_valid = await self.validate_connection()
        return {
            "status": "online" if is_valid else "offline",
            "provider": self.name
        }

    async def fetch_parcels(self, city: str, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Fetches real parcel data from the Cupertino ArcGIS MapServer.
        Uses pagination via resultOffset to handle large datasets.
        """
        logger.info(f"Fetching parcels for {city} via real ArcGIS provider")
        
        parcels = []
        offset = 0
        record_count = min(100, limit)

        async with httpx.AsyncClient(timeout=30.0) as client:
            while len(parcels) < limit:
                params = {
                    "where": "1=1",  # Fetch all records
                    "outFields": "*", # Retrieve all available attributes
                    "f": "json",
                    "resultOffset": offset,
                    "resultRecordCount": record_count,
                    "outSR": "4326"  # Request WGS84 (lat/long) coordinates
                }

                try:
                    response = await client.get(self.parcel_layer_url, params=params)
                    response.raise_for_status()
                    data = response.json()

                    if "error" in data:
                        logger.error(f"ArcGIS API error: {data['error']}")
                        break

                    features = data.get("features", [])
                    if not features:
                        break

                    for feature in features:
                        attr = feature.get("attributes", {})
                        geom = feature.get("geometry", {})
                        
                        # Mapping ArcGIS fields to our internal schema.
                        # Note: Field names are case-sensitive and depend on the service definition.
                        # We attempt common variations for APN and Address.
                        apn = attr.get("APN") or attr.get("apn") or attr.get("PARCEL_ID")
                        address = attr.get("ADDRESS") or attr.get("address") or attr.get("FULL_ADDRESS")
                        
                        # Extracting coordinates from geometry. 
                        # For polygons, we take the first point of the first ring as a proxy for lat/long.
                        lat = None
                        lon = None
                        if isinstance(geom, dict):
                            if "x" in geom and "y" in geom:
                                lat, lon = geom["y"], geom["x"]
                            elif geom.get("rings"):
                                # It's a polygon; take the first point of the outer ring
                                first_ring = geom["rings"][0]
                                if first_ring and first_ring[0] and len(first_ring[0]) >= 2:
                                    lon, lat = first_ring[0][0], first_ring[0][1]

                        parcel = {
                            "apn": apn,
                            "address": address,
                            "latitude": lat,
                            "longitude": lon,
                            "jurisdiction": city,
                            # We can also pass the raw geometry for later WKT conversion in Phase 8
                            "_raw_geometry": geom 
                        }
                        
                        # Basic validation: ensure we have an APN and coordinates to be useful
                        if parcel["apn"] and parcel["latitude"] is not None:
                            parcels.append(parcel)

                    offset += record_count
                    
                    # If we received fewer records than requested, we've reached the end of the dataset
                    if len(features) < record_count:
                        break

                except Exception as e:
                    logger.error(f"Failed to fetch parcels from ArcGIS: {e}")
                    break

            return parcels[:limit]

    async def get_parcels(self, city: str, limit: int = 100) -> List[Dict[str, Any]]:
        return await self.fetch_parcels(city, limit)
