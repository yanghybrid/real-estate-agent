import httpx
from .base import BaseProvider, ProviderMetadata

class CupertinoGISProvider(BaseProvider):
    """
    Real implementation of the Cupertino GIS provider using ArcGIS REST API.
    Targets the Cupertino Parcel MapServer to retrieve property and parcel data.
    """

    def __init__(self, metadata: ProviderMetadata):
        super().__init__(metadata)
        self.base_url = metadata.base_url

    async def validate_connection(self) -> bool:
        # Simple health check by querying a known endpoint
        url = f"{self.base_url}/Parcel/MapServer"
        async with httpx.AsyncClient() as client:
            try:
                resp = await client.get(url, timeout=10)
                resp.raise_for_status()
                return True
            except Exception:
                return False

    async def get_status(self) -> dict:
        """
        Return a minimal status dictionary indicating provider health.
        Includes the provider name for identification.
        """
        return {"status": "online", "provider": self.metadata.name}

    async def fetch_parcels(self, city: str, limit: int = 100) -> list[dict]:
        """
        Retrieve parcel data for the specified city.
        The ArcGIS REST API returns a JSON structure with a 'features' key.
        Each feature contains an 'attributes' dict and a 'geometry'.
        Returns a list of parcel dictionaries in the flat format expected by SyncEngine:
            {
                "apn": <string>,
                "address": <string>,
                "geometry": WKT string
            }
        """
        url = f"{self.base_url}/Parcel/MapServer/0/query"
        params = {
            "where": f"CITY='{city}'",
            "outFields": "*",
            "f": "json",
            "resultRecordCount": limit,
        }
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, params=params, timeout=30)
            resp.raise_for_status()
            data = resp.json()

        parcels: list[dict] = []
        for feature in data.get("features", []):
            attrs = feature.get("attributes", {})
            geometry = feature.get("geometry")

            # Normalize attribute keys to lowercase
            normalized_attrs = {k.lower(): v for k, v in attrs.items()}

            wkt_geom: str | None = None
            if geometry:
                try:
                    # Handle point geometry with x,y fields
                    if "x" in geometry and "y" in geometry:
                        wkt_geom = f"POINT({geometry['x']} {geometry['y']})"
                    else:
                        from shapely.geometry import shape
                        wkt_geom = shape(geometry).wkt
                except Exception:
                    pass

            parcel = {
                "apn": normalized_attrs.get("apn") or normalized_attrs.get("APN"),
                "address": normalized_attrs.get("address") or normalized_attrs.get("ADDRESS"),
                "geometry": wkt_geom,
            }
            parcels.append(parcel)

        return parcels

    async def get_parcels(self, city: str, limit: int = 100) -> list[dict]:
        """
        Alias for fetch_parcels to satisfy sync engine expectations.
        """
        return await self.fetch_parcels(city, limit)
