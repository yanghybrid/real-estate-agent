import base64
from io import BytesIO
from PIL import Image
from typing import Tuple, Optional
from shapely.geometry import shape, box
from shapely.wkt import loads as load_wkt
from core.logger import logger

class ImageUtils:
    """Utilities for geospatial image processing and bounding box calculation."""

    @staticmethod
    def get_buffered_bbox(wkt_geometry: str, buffer_meters: float = 3.0) -> Tuple[float, float, float, float]:
        """
        Calculates a buffered bounding box from a WKT geometry string.
        Returns (min_x, min_y, max_x, max_y).
        """
        try:
            geom = load_wkt(wkt_geometry)
            # Note: buffer() in shapely uses the units of the coordinate system.
            # For WGS84 (lat/lon), 3 meters is roughly 0.000027 degrees.
            degree_buffer = buffer_meters / 111320.0 
            buffered_geom = geom.buffer(degree_buffer)
            bounds = buffered_geom.bounds  # (minx, miny, maxx, maxy)
            return bounds
        except Exception as e:
            logger.error(f"Failed to calculate buffered bbox from WKT: {e}")
            raise

    @staticmethod
    def validate_image_content(content: bytes) -> bool:
        """Basic check if the content is a valid image."""
        if not content or len(content) < 100:
            return False
        try:
            with Image.open(BytesIO(content)) as image:
                if image.format not in ("JPEG", "PNG"):
                    return False
                image.load()
                return True
        except (OSError, ValueError):
            return False

    @staticmethod
    def image_to_base64(image_path: str) -> str:
        """Converts an image file to a base64 encoded string for API transmission."""
        try:
            with open(image_path, "rb") as image_file:
                return base64.b64encode(image_file.read()).decode('utf-8')
        except Exception as e:
            logger.error(f"Failed to convert image to base64: {e}")
            raise
