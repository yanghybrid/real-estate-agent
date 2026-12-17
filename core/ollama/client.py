import httpx
import json
from typing import Any, Dict, Optional
from core.logger import logger

class OllamaClient:
    def __init__(self, base_url: str, model_name: str, timeout: int = 60):
        self.base_url = base_url.rstrip('/')
        self.model_name = model_name
        self.timeout = timeout

    async def generate_text(self, prompt: str) -> str:
        """Performs standard text inference."""
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "stream": False
        }
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(url, json=payload)
                response.raise_for_status()
                return response.json().get("response", "")
            except Exception as e:
                logger.error(f"Ollama text generation failed: {e}")
                raise

    async def generate_vision(self, prompt: str, image_base64: str) -> str:
        """Performs vision inference using base64 encoded images."""
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "images": [image_base64],
            "stream": False
        }
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(url, json=payload)
                response.raise_for_status()
                return response.json().get("response", "")
            except Exception as e:
                logger.error(f"Ollama vision generation failed: {e}")
                raise

    async def generate_structured_json(self, prompt: str, image_base64: Optional[str] = None, *, schema: Optional[dict] = None) -> Dict[str, Any]:
        """Forces the model to output valid JSON."""
        # We append instructions to ensure JSON format
        json_prompt = f"{prompt}\n\nReturn ONLY a valid JSON object."
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": self.model_name,
            "prompt": json_prompt,
            "stream": False,
            "format": schema or "json"
        }
        if image_base64:
            payload["images"] = [image_base64]
            payload["options"] = {"temperature": 0, "num_predict": 1200}
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(url, json=payload)
                response.raise_for_status()
                content = response.json().get("response", "{}")
                return json.loads(content)
            except Exception as e:
                logger.error(f"Ollama structured JSON generation failed: {e}")
                raise
