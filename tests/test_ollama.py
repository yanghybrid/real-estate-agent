import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from core.ollama.client import OllamaClient

def test_generate_text_success():
    """Tests successful text generation with mocked HTTP response using asyncio.run."""
    client = OllamaClient(base_url="http://localhost:11434", model_name="test-model")
    
    mock_response = MagicMock()
    mock_response.json.return_value = {"response": "Hello World"}
    mock_response.raise_for_status = MagicMock()

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        result = asyncio.run(client.generate_text("Hi"))
        assert result == "Hello World"

def test_generate_structured_json_success():
    """Tests successful JSON generation with mocked HTTP response using asyncio.run."""
    client = OllamaClient(base_url="http://localhost:11434", model_name="test-model")
    
    mock_response = MagicMock()
    mock_response.json.return_value = {"response": '{"issue": "roof damage", "confidence": 0.9}'}
    mock_response.raise_for_status = MagicMock()

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        result = asyncio.run(client.generate_structured_json("Analyze this"))
        assert result["issue"] == "roof damage"
        assert result["confidence"] == 0.9
