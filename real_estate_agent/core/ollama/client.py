import json
from typing import Any, Dict

import httpx


class OllamaClient:
    def __init__(self, base_url: str, model_name: str, timeout: int = 60):
        self.base_url = base_url.rstrip("/")
        self.model_name = model_name
        self.timeout = timeout

    async def generate_text(self, prompt: str) -> str:
        payload = {"model": self.model_name, "prompt": prompt}
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}/api/generate", json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data.get("response", "")

    async def generate_vision(self, prompt: str, image_base64: str) -> str:
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "images": [image_base64],
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}/api/generate", json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data.get("response", "")

    async def generate_structured_json(self, prompt: str) -> Dict[str, Any]:
        """
        The Ollama API returns a JSON string in the `response` field.
        This helper parses that string and returns a Python dict.
        """
        payload = {"model": self.model_name, "prompt": prompt}
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}/api/generate", json=payload)
            resp.raise_for_status()
            data = resp.json()
            # The response is a JSON string; parse it.
            try:
                return json.loads(data.get("response", "{}"))
            except json.JSONDecodeError:
                return {}
