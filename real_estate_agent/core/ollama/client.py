import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx


class OllamaClient:
    """
    A lightweight wrapper around the local Ollama HTTP API.
    Provides model discovery, capability checks and both text & vision inference.
    """

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        timeout: int = 60,
        *,
        endpoint: Optional[str] = None,
        model_name: Optional[str] = None,
    ) -> None:
        """
        Parameters
        ----------
        base_url : str, optional
            Base URL of the Ollama instance. Deprecated in favour of ``endpoint``.
        timeout : int, optional
            Timeout for HTTP requests.
        endpoint : str, optional
            Alternative name for ``base_url`` to match older code.
        model_name : str, optional
            Default model name to use when none is supplied to a request.
        """
        # Prefer the newer ``endpoint`` keyword if provided
        self.base_url = (endpoint or base_url).rstrip("/")
        self.timeout = timeout
        self._session = httpx.Client(timeout=self.timeout)
        self.model_name: Optional[str] = model_name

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
    # Text inference (synchronous helper)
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
            "model": model_name or self.model_name or self._default_model(),
            "prompt": prompt,
            "temperature": temperature,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        resp = self._session.post(f"{self.base_url}/api/chat", json=payload)
        resp.raise_for_status()
        return resp.json()

    # --------------------------------------------------------------------- #
    # Vision inference (synchronous helper)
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
            "model": model_name or self.model_name or self._default_model(),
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
    # Async helpers used by the test suite
    # --------------------------------------------------------------------- #

    async def generate_text(self, prompt: str) -> str:
        """
        Asynchronous wrapper that mimics the old ``generate_text`` API.
        Returns the raw string response from Ollama.
        """
        payload = {
            "model": self.model_name or self._default_model(),
            "prompt": prompt,
            "stream": False,
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}/api/generate", json=payload)
            resp.raise_for_status()
            return resp.json()["response"]

    async def generate_structured_json(self, prompt: str) -> Dict[str, Any]:
        """
        Asynchronous wrapper that mimics the old ``generate_structured_json`` API.
        Parses the JSON string returned by Ollama into a Python dict.
        """
        payload = {
            "model": self.model_name or self._default_model(),
            "prompt": prompt,
            "stream": False,
            "format": "json",
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}/api/generate", json=payload)
            resp.raise_for_status()
            raw = resp.json()["response"]
            return json.loads(raw)

    async def generate_vision(self, prompt: str, image_base64: str) -> str:
        """
        Asynchronous wrapper that mimics the old ``generate_vision`` API.
        Expects a base64 encoded image string and returns the model's raw response.
        """
        payload = {
            "model": self.model_name or self._default_model(),
            "prompt": prompt,
            "images": [image_base64],
            "stream": False,
            "format": "json",
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}/api/generate", json=payload)
            resp.raise_for_status()
            return resp.json()["response"]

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
