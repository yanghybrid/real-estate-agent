import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx


class OllamaClient:
    """
    A lightweight wrapper around the local Ollama HTTP API.
    Provides model discovery, capability checks and both text & vision inference.
    """

    def __init__(self, base_url: str = "http://localhost:11434", timeout: int = 60):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._session = httpx.Client(timeout=self.timeout)

    # --------------------------------------------------------------------- #
    # Model discovery & capability checks
    # --------------------------------------------------------------------- #

    def list_models(self) -> List[str]:
        """
        Return a list of all models currently available in the Ollama instance.
        """
        resp = self._session.get(f"{self.base_url}/api/tags")
        resp.raise_for_status()
        data = resp.json()
        return [m["name"] for m in data.get("models", [])]

    def is_model_supported(self, model_name: str) -> bool:
        """
        Check whether a given model name exists in the local Ollama instance.
        """
        return model_name in self.list_models()

    def get_model_info(self, model_name: str) -> Dict[str, Any]:
        """
        Retrieve detailed information about a specific model.
        """
        resp = self._session.get(f"{self.base_url}/api/show", params={"name": model_name})
        resp.raise_for_status()
        return resp.json()

    # --------------------------------------------------------------------- #
    # Text inference
    # --------------------------------------------------------------------- #

    def chat(
        self,
        prompt: str,
        model_name: Optional[str] = None,
        temperature: float = 0.1,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Send a plain text prompt to the Ollama API and return the parsed JSON response.
        """
        payload = {
            "model": model_name or self._default_model(),
            "prompt": prompt,
            "temperature": temperature,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        resp = self._session.post(f"{self.base_url}/api/chat", json=payload)
        resp.raise_for_status()
        return resp.json()

    # --------------------------------------------------------------------- #
    # Vision inference
    # --------------------------------------------------------------------- #

    def chat_with_image(
        self,
        prompt: str,
        image_path: Path | str,
        model_name: Optional[str] = None,
        temperature: float = 0.1,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Send a prompt together with an image to the Ollama API.
        The response is expected to be JSON that can be parsed into a pydantic model.
        """
        if isinstance(image_path, str):
            image_path = Path(image_path)

        payload: Dict[str, Any] = {
            "model": model_name or self._default_model(),
            "prompt": prompt,
            "temperature": temperature,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        files = {"image": image_path.open("rb")}

        resp = self._session.post(
            f"{self.base_url}/api/chat",
            data=payload,
            files=files,
        )
        resp.raise_for_status()
        return resp.json()

    # --------------------------------------------------------------------- #
    # Helpers
    # --------------------------------------------------------------------- #

    def _default_model(self) -> str:
        """
        Return the first available model that supports vision.
        If none is found, raise an exception.
        """
        for name in self.list_models():
            info = self.get_model_info(name)
            if info.get("details", {}).get("supports_vision"):
                return name
        raise RuntimeError("No vision-capable model found in Ollama instance.")
