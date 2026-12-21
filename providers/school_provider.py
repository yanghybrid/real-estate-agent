import json
import os
from pathlib import Path

from shapely.wkt import loads

from providers.base import BaseProvider


class SchoolProvider(BaseProvider):
    """Import district and school records grouped by city, with WGS84 boundaries."""

    async def validate_connection(self):
        return Path(os.getenv("REA_SCHOOLS_FILE", "")).is_file()

    async def get_status(self):
        return {
            "provider": self.name,
            "status": "available"
            if await self.validate_connection()
            else "unavailable",
        }

    async def fetch_schools(self, city, limit=50):
        if not await self.validate_connection():
            raise ValueError("Configure REA_SCHOOLS_FILE with verified school data")
        rows = json.loads(Path(os.environ["REA_SCHOOLS_FILE"]).read_text())[city][
            :limit
        ]
        for row in rows:
            geom = loads(row["boundary_wkt"])
            if (
                geom.is_empty
                or not geom.is_valid
                or geom.geom_type not in ("Polygon", "MultiPolygon")
            ):
                raise ValueError("Invalid attendance boundary")
            if row["school"].get("rating") is not None and not row["school"].get(
                "rating_source"
            ):
                raise ValueError("Missing school rating source")
        return rows
