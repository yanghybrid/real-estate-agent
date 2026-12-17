import httpx
from pathlib import Path

class ArcGISImageryProvider:
    def __init__(self, metadata):
        self.metadata = metadata

    async def validate_connection(self) -> bool:
        return True

    async def get_status(self) -> dict:
        return {"status": "ok"}

    async def fetch_image(
        self,
        bbox: tuple,
        size: tuple,
        year: int,
    ) -> bytes:
        """
        Fetches an image from the ArcGIS ImageServer.
        Returns raw JPEG bytes.
        """
        url = f"{self.metadata.base_url}/exportImage"
        params = {
            "bbox": ",".join(map(str, bbox)),
            "size": f"{size[0]},{size[1]}",
            "format": "jpg",
            "f": "json",
        }
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
            img_url = data.get("imageUrl")
            if not img_url:
                raise RuntimeError("No image URL returned by ArcGIS")

            img_resp = await client.get(img_url)
            img_resp.raise_for_status()
            return img_resp.content
