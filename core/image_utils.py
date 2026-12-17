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

    @staticmethod
    def parcel_image(image_path: str, wkt_geometry: str) -> str:
        """Mask neighboring lots using the square Web Mercator export extent."""
        import math
        from PIL import ImageDraw

        geom = load_wkt(wkt_geometry)
        if geom.geom_type not in ("Polygon", "MultiPolygon"):
            return ImageUtils.image_to_base64(image_path)

        def project(lat):
            return math.degrees(math.asinh(math.tan(math.radians(lat))))

        west, south, east, north = ImageUtils.get_buffered_bbox(wkt_geometry)
        bottom, top = project(south), project(north)
        with Image.open(image_path) as source:
            image = source.convert("RGB")
        width, height = image.size
        scale = min(width / (east - west), height / (top - bottom))

        def pixels(ring):
            return [(width / 2 + (x - (west + east) / 2) * scale,
                     height / 2 - (project(y) - (top + bottom) / 2) * scale)
                    for x, y, *_ in ring.coords]

        mask = Image.new("L", image.size)
        draw = ImageDraw.Draw(mask)
        for part in getattr(geom, "geoms", [geom]):
            draw.polygon(pixels(part.exterior), fill=255)
            for hole in part.interiors:
                draw.polygon(pixels(hole), fill=0)
        image = Image.composite(image, Image.new("RGB", image.size, "#808080"), mask)
        output = BytesIO()
        image.save(output, "JPEG", quality=95)
        return base64.b64encode(output.getvalue()).decode("ascii")
