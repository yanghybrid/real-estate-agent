import base64
import httpx
import json
from typing import List, Optional
from worker.schemas import Observation

class OllamaClient:
    def __init__(
        self, 
        endpoint: str = "http://localhost:11434", 
        model: str = "gemma3:4b",
        timeout: int = 180,
        temperature: float = 0.0
    ):
        self.endpoint = endpoint.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.temperature = temperature

    async def analyze_image(self, image_bytes: bytes, prompt: str) -> List[Observation]:
        """
        Sends the image to Ollama and returns a list of structured observations.
        """
        base64_image = base64.b64encode(image_bytes).decode("utf-8")
        
        payload = {
            "model": self.model,
            "prompt": prompt,
            "images": [base64_image],
            "stream": False,
            "format": "json",
            "options": {
                "temperature": self.temperature
            }
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(
                    f"{self.endpoint}/api/generate", 
                    json=payload
                )
                response.raise_for_status()
                
                result = response.json()
                raw_content = result.get("response", "{}")
                
                # Parse the JSON string returned by the model
                data = json.loads(raw_content)
                
                # The model should return a list of observations under an 'observations' key
                # or directly as a list depending on how the prompt is structured.
                # We assume the prompt instructs it to return: {"observations": [...]}
                if isinstance(data, dict) and "observations" in data:
                    obs_list = data["observations"]
                elif isinstance(data, list):
                    obs_list = data
                else:
                    obs_list = []

                # Validate each observation against the Pydantic model
                from worker.schemas import Observation as ObsSchema
                return [ObsSchema(**o) for o in obs_list]

            except json.JSONDecodeError as e:
                raise ValueError(f"Failed to parse Ollama JSON response: {str(e)}")
            except httpx.HTTPStatusError as e:
                raise RuntimeError(f"Ollama API error: {e.response.status_code} - {e.response.text}")
            except Exception as e:
                raise RuntimeError(f"Unexpected error during Ollama inference: {str(e)}")

    async def check_model_availability(self) -> bool:
        """Verifies that the requested model is available in Ollama."""
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.get(f"{self.endpoint}/api/tags")
                response.raise_for_status()
                models = response.json().get("models", [])
                return any(m["name"].split(":")[0] == self.model.split(":")[0] for m in models)
        except Exception:
            return False
