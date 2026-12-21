#!/usr/bin/env python3
"""
Benchmark script for the real_estate_agent worker processing loop.

The benchmark measures how many messages can be processed per second when
the Ollama client returns a deterministic response.  It uses an in‑memory
mock of Kafka and a temporary SQLite database.
"""

import asyncio
import time
from pathlib import Path

from real_estate_agent.core.database.manager import DatabaseManager
from real_estate_agent.core.image_validator import ImageValidator
from real_estate_agent.core.ollama.client import OllamaClient
from core.reliability.dedup_store import DeduplicationStore
from core.reliability.retry_manager import RetryManager
from core.reliability.dlq_handler import DLQHandler

# Import the worker processing function
from real_estate_agent.worker.__main__ import process_message


class MockMessage:
    """Simple mock of confluent_kafka.Message."""

    def __init__(self, key: bytes, value: bytes, headers):
        self._key = key
        self._value = value
        self._headers = headers

    def key(self) -> bytes:
        return self._key

    def value(self) -> bytes:
        return self._value

    def headers(self):
        return self._headers

    def topic(self):
        return "analysis_input"

    def partition(self):
        return 0

    def offset(self):
        return 0

    def error(self):
        return None


class MockConsumer:
    """Mock consumer that yields a fixed number of messages."""

    def __init__(self, count: int):
        self.count = count
        self.index = 0

    def poll(self, timeout=1.0):
        if self.index < self.count:
            msg = MockMessage(
                key=b"task-%d" % self.index,
                value=b"\xff\xd8\xff\xe0" + b"\x00" * 100,
                headers=[
                    ("schema_version", b"1.0"),
                    ("task_id", f"task-{self.index}".encode()),
                    ("image_year", b"2024"),
                    ("image_format", b"jpeg"),
                    ("image_sha256", b"d41d8cd98f00b204e9800998ecf8427e"),
                    ("model_name", b"gemma3:4b"),
                    ("prompt_version", b"v1"),
                    ("retry_count", b"0"),
                    ("created_at", b"2024-01-01T12:00:00Z"),
                ],
            )
            self.index += 1
            return msg
        return None

    def commit(self, msg):
        pass


class MockProducer:
    """Mock producer that discards messages."""

    def publish(self, topic, key=None, value=None, schema=None):
        pass

    def publish_result(self, result):
        pass

    def publish_to_retry(self, task_id, image_bytes, headers):
        pass

    def publish_to_dlq(self, task_id, image_bytes, headers, error_reason):
        pass


async def main():
    # Setup
    db_path = Path("tmp_benchmark.db")
    if db_path.exists():
        db_path.unlink()
    db_manager = DatabaseManager(str(db_path))
    validator = ImageValidator()
    ollama_client = OllamaClient(base_url="http://localhost:11434", model_name="gemma3:4b")

    # Patch the Ollama client to return a deterministic response
    async def fake_chat(prompt, image_path):
        return {
            "observations": [
                {"category": "ROOF", "condition": "POOR",
                 "evidence_description": "Cracked shingles",
                 "confidence": 0.8,
                 "visibility_status": "visible"}
            ]
        }

    ollama_client.chat_with_image = fake_chat

    dedup_store = DeduplicationStore(str(db_path.with_name("dedup.db")))
    dlq_handler = DLQHandler(producer=MockProducer(), dlq_topic="analysis_dlq")
    retry_manager = RetryManager(max_retries=1, initial_delay=0.01, backoff_factor=1)

    consumer = MockConsumer(count=1000)
    producer = MockProducer()

    @retry_manager.retry
    async def safe_process():
        await process_message(
            consumer,
            producer,
            db_manager,
            validator,
            ollama_client,
            dedup_store,
            dlq_handler,
        )

    start = time.perf_counter()
    processed = 0
    while True:
        msg = consumer.poll()
        if not msg:
            break
        await safe_process()
        processed += 1

    elapsed = time.perf_counter() - start
    print(f"Processed {processed} messages in {elapsed:.2f}s "
          f"({processed/elapsed:.2f} msgs/s)")


if __name__ == "__main__":
    asyncio.run(main())
