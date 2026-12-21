import asyncio
import json
from unittest.mock import MagicMock, patch

import pytest

# Import the worker components
from real_estate_agent.worker.kafka_consumer import KafkaConsumerWrapper
from real_estate_agent.worker.kafka_producer import KafkaProducerWrapper
from real_estate_agent.core.database.manager import DatabaseManager
from real_estate_agent.core.image_validator import ImageValidator
from real_estate_agent.core.ollama.client import OllamaClient
from core.reliability.dedup_store import DeduplicationStore
from core.reliability.retry_manager import RetryManager
from core.reliability.dlq_handler import DLQHandler

# Import the processing function for direct use in tests
from real_estate_agent.worker.__main__ import process_message


class MockMessage:
    """Simple mock of confluent_kafka.Message."""

    def __init__(self, key: bytes, value: bytes, headers: list[tuple[str, bytes]]):
        self._key = key
        self._value = value
        self._headers = headers

    def key(self) -> bytes:
        return self._key

    def value(self) -> bytes:
        return self._value

    def headers(self) -> list[tuple[str, bytes]]:
        return self._headers

    def topic(self) -> str:
        return "analysis_input"

    def partition(self) -> int:
        return 0

    def offset(self) -> int:
        return 0

    def error(self):
        # No error
        return None


@pytest.fixture
def mock_consumer():
    """Return a KafkaConsumerWrapper that yields a single mock message."""
    consumer = KafkaConsumerWrapper(
        config={
            "bootstrap.servers": "localhost:9092",
            "group.id": "mock-consumer",
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
        },
        topic="analysis_input",
    )
    # Patch the poll method to return our mock message
    msg = MockMessage(
        key=b"test-task-123",
        value=b"\xff\xd8\xff\xe0" + b"\x00" * 100,  # minimal JPEG bytes
        headers=[
            ("schema_version", b"1.0"),
            ("task_id", b"test-task-123"),
            ("image_year", b"2024"),
            ("image_format", b"jpeg"),
            ("image_sha256", b"d41d8cd98f00b204e9800998ecf8427e"),
            ("model_name", b"gemma3:4b"),
            ("prompt_version", b"v1"),
            ("retry_count", b"0"),
            ("created_at", b"2024-01-01T12:00:00Z"),
        ],
    )
    consumer.poll = MagicMock(return_value=msg)
    return consumer


@pytest.fixture
def mock_producer():
    """Return a KafkaProducerWrapper that records published messages."""
    producer = KafkaProducerWrapper(bootstrap_servers="localhost:9092")
    # Store published results in a list for inspection
    producer.published_results = []

    def publish_mock(topic, key=None, value=None, schema=None):
        producer.published_results.append(
            {"topic": topic, "key": key, "value": value}
        )

    producer.publish = MagicMock(side_effect=publish_mock)
    return producer


@pytest.fixture
def db_manager(tmp_path):
    """Return a DatabaseManager using a temporary SQLite file."""
    return DatabaseManager(str(tmp_path / "test.db"))


@pytest.fixture
def ollama_client():
    """Return an OllamaClient that returns a deterministic response."""
    client = OllamaClient(base_url="http://localhost:11434", model_name="gemma3:4b")
    # Patch the chat_with_image method to return a fixed observation list
    async def fake_chat(prompt, image_path):
        return {
            "observations": [
                {
                    "category": "ROOF",
                    "condition": "POOR",
                    "evidence_description": "Cracked shingles",
                    "confidence": 0.8,
                    "visibility_status": "visible",
                }
            ]
        }

    client.chat_with_image = fake_chat
    return client


@pytest.fixture
def dedup_store(tmp_path):
    """Return a DeduplicationStore using a temporary file."""
    return DeduplicationStore(str(tmp_path / "dedup.db"))


@pytest.fixture
def dlq_handler(mock_producer):
    """Return a DLQHandler that uses the mock producer."""
    return DLQHandler(producer=mock_producer, dlq_topic="analysis_dlq")


@pytest.mark.asyncio
async def test_kafka_integration_mock(
    mock_consumer,
    mock_producer,
    db_manager,
    ollama_client,
    dedup_store,
    dlq_handler,
):
    """Test the worker pipeline using mocked Kafka components."""
    retry_manager = RetryManager(max_retries=1, initial_delay=0.01, backoff_factor=1)

    @retry_manager.retry
    async def safe_process():
        await process_message(
            mock_consumer,
            mock_producer,
            db_manager,
            ImageValidator(),
            ollama_client,
            dedup_store,
            dlq_handler,
        )

    # Run the worker once
    await safe_process()

    # Verify that a result was published to the 'analysis_done' topic
    assert any(
        r["topic"] == "analysis_done" for r in mock_producer.published_results
    ), "Result not published"

    # Verify database entry exists
    rows = db_manager.execute_query("SELECT * FROM ai_analysis_results")
    assert len(rows) > 0, "No analysis result persisted"

    # Verify that the dedup store recorded the task ID
    assert dedup_store.exists("test-task-123"), "Task not marked as processed"
