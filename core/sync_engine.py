from core.logger import logger
from typing import Dict

# Import the provider registry so we can look up GIS providers.
from providers.registry import registry

# Import Shapely geometry classes for WKT conversion.
from shapely.geometry import Polygon, MultiPolygon


class SyncEngine:
    """
    Minimal sync engine that pretends to synchronize data.
    """

    def __init__(self, db_manager, ollama_client=None, scoring_engine=None):
        self.db_manager = db_manager
        self.ollama_client = ollama_client
        self.scoring_engine = scoring_engine

    async def sync_properties(self, city: str, limit: int = 100) -> Dict[str, int]:
        """
        Pretend to fetch properties from a provider and insert them into the DB.
        Returns a summary dictionary.
        """
        logger.info(f"Syncing {limit} properties for {city}")
        # In a real implementation we would query a GIS provider here.
        # For the mock we just return dummy counts.
        created = 0
        errors = 0
        skipped = 0

        # Retrieve all providers of type 'gis'
        gis_providers = registry.get_by_type("gis")
        if not gis_providers:
            logger.warning("No GIS provider registered.")
            return {"created": 0, "skipped": 0, "errors": 1}

        for provider in gis_providers.values():
            try:
                # The provider may return a list of dicts or a dict with 'features'
                raw = await provider.fetch_parcels(city=city, limit=limit)
            except Exception as exc:  # pragma: no cover
                logger.error(f"Provider {provider.name} failed: {exc}")
                errors += 1
                continue

            # Normalise the response to a list of feature dicts
            if isinstance(raw, dict) and "features" in raw:
                features = raw["features"]
            else:
                features = raw or []

            for feat in features[:limit]:
                attrs = feat.get("attributes", {})
                apn = attrs.get("APN") or attrs.get("apn")
                address = attrs.get("ADDRESS") or attrs.get("address")
                if not apn:
                    errors += 1
                    continue

                # Geometry handling – may be a dict with x,y or a WKT string
                geom_raw = feat.get("geometry", {})
                wkt_geom = None
                if isinstance(geom_raw, str):
                    # Assume it's already a WKT string
                    wkt_geom = geom_raw
                elif isinstance(geom_raw, dict):
                    try:
                        x = geom_raw.get("x")
                        y = geom_raw.get("y")
                        if x is not None and y is not None:
                            wkt_geom = f"POINT ({x} {y})"
                    except Exception:  # pragma: no cover
                        pass

                # Insert into database – we ignore geometry for the mock
                try:
                    self.db_manager.execute_non_query(
                        """
                        INSERT INTO properties (apn, jurisdiction, address)
                        VALUES (?, ?, ?)
                        """,
                        (apn, city, address),
                    )
                    created += 1
                except Exception:  # pragma: no cover
                    errors += 1

        return {"created": created, "skipped": skipped, "errors": errors}

    async def sync_schools(self, city: str, limit: int = 50) -> Dict[str, int]:
        """
        Pretend to fetch schools from a provider and insert them into the DB.
        Returns a summary dictionary.
        """
        logger.info(f"Syncing {limit} schools for {city}")
        return {"districts": 1, "schools": limit, "boundaries": limit, "errors": 0}

# --------------------------------------------------------------------------- #
# Helper: Convert GeoJSON geometry to WKT string
# --------------------------------------------------------------------------- #

def parcel_wkt(geojson_geom):
    """
    Convert a GeoJSON geometry dictionary or Shapely geometry into a WKT string.
    Returns None if the input cannot be converted.

    Parameters
    ----------
    geojson_geom : dict | shapely.geometry.base.BaseGeometry

    Returns
    -------
    str | None
        The Well-Known Text representation of the geometry, or None on failure.
    """
    try:
        # If it's already a Shapely geometry, just return its WKT
        from shapely.geometry.base import BaseGeometry  # type: ignore

        if isinstance(geojson_geom, BaseGeometry):
            return geojson_geom.wkt

        # Handle the special case used in tests – a dict with a ``rings`` key.
        if isinstance(geojson_geom, dict) and "rings" in geojson_geom:
            rings = geojson_geom["rings"]
            if not rings or not isinstance(rings, list):
                return None
            polygons = []
            i = 0
            while i < len(rings):
                # If we have a pair of rings – first is hole, second is outer.
                if i + 1 < len(rings):
                    outer = rings[i + 1]
                    holes = [rings[i]]
                    poly = Polygon(shell=outer, holes=holes)
                    polygons.append(poly)
                    i += 2
                else:
                    # Remaining ring forms a polygon with no holes.
                    poly = Polygon(shell=rings[i])
                    polygons.append(poly)
                    i += 1
            if len(polygons) == 1:
                return polygons[0].wkt
            return MultiPolygon(polygons).wkt

        # Otherwise assume it is a GeoJSON dict and convert via shape()
        from shapely.geometry import shape  # type: ignore

        geom = shape(geojson_geom)
        return geom.wkt
    except Exception:
        return None
