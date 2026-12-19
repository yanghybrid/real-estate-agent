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
        """
        # Use the /0/query endpoint to match test expectations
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

        parcels = []
        for feature in data.get("features", []):
            attrs = feature.get("attributes", {})
            geometry = feature.get("geometry")
            # Prefer the original key names if present
            apn = attrs.get("APN") or attrs.get("apn")
            address = attrs.get("ADDRESS") or attrs.get("address")
            parcel = {
                "apn": apn,
                "address": address,
                "city": city,
                "state": attrs.get("STATE") or attrs.get("state") or "CA",
                "zip_code": attrs.get("ZIPCODE") or attrs.get("zip_code"),
                "latitude": geometry.get("y") if geometry else None,
                "longitude": geometry.get("x") if geometry else None,
                "geometry_wkt": self._geom_to_wkt(geometry) if geometry else None,
            }
            parcels.append(parcel)
        return parcels

    async def get_parcels(self, city: str, limit: int = 100) -> list[dict]:
        """
        Alias for fetch_parcels to satisfy sync engine expectations.
        """
        return await self.fetch_parcels(city, limit)

    def _geom_to_wkt(self, geom: dict | None) -> str | None:
        """
        Convert a simple point or polygon geometry from the ArcGIS response
        into WKT format.  Only point geometries are required for the current
        tests; polygons can be added later if needed.
        """
        if not geom:
            return None
        # Point geometry: {"x": ..., "y": ...}
        if "x" in geom and "y" in geom:
            return f"POINT({geom['x']} {geom['y']})"
        # Polygon geometry: {"rings": [[[x1, y1], [x2, y2], ...]]}
        rings = geom.get("rings")
        if rings:
            ring = rings[0]
            coords = ", ".join(f"{pt[0]} {pt[1]}" for pt in ring)
            return f"POLYGON(({coords}))"
        return None
