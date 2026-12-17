import asyncio
import json
from unittest.mock import patch

import httpx
import pytest

from core.ollama.client import OllamaClient

BASE_URL = "http://localhost:11434"
URL = f"{BASE_URL}/api/generate"


@pytest.fixture
def client():
    return OllamaClient(base_url=BASE_URL, model_name="test-model")


@pytest.fixture
def post():
    # Only the request is asynchronous. Use HTTPX's real response methods.
    with patch.object(httpx.AsyncClient, "post") as mock_post:
        yield mock_post


def response(content, status=200):
    return httpx.Response(status, json=content, request=httpx.Request("POST", URL))


def test_generate_text_success(client, post):
    post.return_value = response({"response": "Hello World"})
    assert asyncio.run(client.generate_text("Hi")) == "Hello World"
    post.assert_awaited_once_with(
        URL, json={"model": "test-model", "prompt": "Hi", "stream": False}
    )


def test_generate_structured_json_success(client, post):
    expected = {"issue": "roof damage", "confidence": 0.9}
    post.return_value = response({"response": json.dumps(expected)})
    assert asyncio.run(client.generate_structured_json("Analyze this")) == expected
    assert post.await_args.kwargs["json"]["format"] == "json"


def test_generate_vision(client, post):
    post.return_value = response({"response": "A house"})
    assert asyncio.run(client.generate_vision("Describe", "YWJj")) == "A house"
    assert post.await_args.kwargs["json"]["images"] == ["YWJj"]


def test_http_error(client, post):
    post.return_value = response({"error": "unavailable"}, status=503)
    with pytest.raises(httpx.HTTPStatusError) as exc:
        asyncio.run(client.generate_text("Hi"))
    assert exc.value.response.status_code == 503


def test_invalid_model_json(client, post):
    post.return_value = response({"response": "invalid"})
    with pytest.raises(json.JSONDecodeError):
        asyncio.run(client.generate_structured_json("Analyze this"))
