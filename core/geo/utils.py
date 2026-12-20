import numpy as np
from typing import Tuple, List
from shapely.geometry import box, Polygon, Point
from shapely.ops import transform
import pyproj
import geopandas as gpd

class GeoUtils:
    """Utilities for geographic operations and coordinate transformations."""

    @staticmethod
    def transform_point(x: float, y: float, from_crs: str, to_crs: str) -> Tuple[float, float]:
        """Transforms a single point from one CRS to another."""
        transformer = pyproj.Transformer.from_crs(from_crs, to_crs, always_xy=True)
        return transformer.transform(x, y)

    @staticmethod
    def transform_geometry(geometry, from_crs: str, to_crs: str):
        """Transforms a shapely geometry from one CRS to another."""
        project = pyproj.Transformer.from_crs(from_crs, to_crs, always_xy=True).transform
        return transform(project, geometry)

    @staticmethod
    def get_bounding_box(geometry, buffer_meters: float = 0.0, from_crs: str = "EPSG:4326", to_crs: str = "EPSG:3857") -> Tuple[float, float, float, float]:
        """
        Calculates a bounding box for a geometry with an optional buffer in meters.
        Returns (minx, miny, maxx, maxy) in the target CRS.
        """
        # 1. Transform geometry to a metric CRS (like Web Mercator) to apply meter-based buffer
        metric_geometry = GeoUtils.transform_geometry(geometry, from_crs, to_crs)
        
        if buffer_meters > 0:
            metric_geometry = metric_geometry.buffer(buffer_meters)
            
        bounds = metric_geometry.bounds  # (minx, miny, maxx, maxy)
        return bounds

    @staticmethod
    def create_buffered_bbox_gdf(geometry, buffer_meters: float, from_crs: str, to_crs: str) -> gpd.GeoDataFrame:
        """Creates a GeoDataFrame containing the buffered bounding box of a geometry."""
        bounds = GeoUtils.get_bounding_box(geometry, buffer_meters, from_crs, to_crs)
        bbox_poly = box(*bounds)
        return gpd.GeoDataFrame({'geometry': [bbox_poly]}, crs=to_crs)
