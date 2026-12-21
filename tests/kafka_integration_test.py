import asyncio
import json
import os
import tempfile
from pathlib import Path

import pytest
from confluent_kafka import Producer, Consumer, KafkaError, TopicPartition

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

# --------------------------------------------------------------------------- #
# Test configuration – these topics must exist in the test Kafka cluster
# --------------------------------------------------------------------------- #

KAFKA_BOOTSTRAP = "localhost:9092"
INPUT_TOPIC = "analysis_input_test"
OUTPUT_TOPIC = "analysis_done_test"
RETRY_TOPIC = "analysis_retry_test"
DLQ_TOPIC = "analysis_dlq_test"

@pytest.fixture(scope="module")
def kafka_setup():
    # Create topics (in a real test you would use an embedded Kafka or a test cluster)
    yield

@pytest.mark.asyncio
async def test_full_worker_pipeline(kafka_setup):
    # Generate a tiny JPEG image for the test
    from PIL import Image
    img = Image.new("RGB", (10, 10), color="white")
    temp_img_path = Path(tempfile.mkdtemp()) / "test_image.jpg"
    img.save(temp_img_path)

    with open(temp_img_path, "rb") as f:
        img_bytes = f.read()

    # Setup producer to send a test image
    prod = Producer({"bootstrap.servers": KAFKA_BOOTSTRAP})
    headers = [
        ("schema_version", b"1.0"),
        ("task_id", b"test-task-123"),
        ("image_year", b"2024"),
        ("image_format", b"jpeg"),
        ("image_sha256", b"d41d8cd98f00b204e9800998ecf8427e"),
        ("model_name", b"gemma3:4b"),
        ("prompt_version", b"v1"),
        ("retry_count", b"0"),
        ("created_at", b"2024-01-01T12:00:00Z"),
    ]
    prod.produce(topic=INPUT_TOPIC, key=b"test-task-123", value=img_bytes, headers=headers)
    prod.flush()

    # Setup consumer to read the result
    cons = Consumer({
        "bootstrap.servers": KAFKA_BOOTSTRAP,
        "group.id": "test-consumer",
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
    })
    cons.subscribe([OUTPUT_TOPIC])

    # Run a single iteration of the worker loop
    consumer = KafkaConsumerWrapper(
        config={
            "bootstrap.servers": KAFKA_BOOTSTRAP,
            "group.id": "worker-test",
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
        },
        topic=INPUT_TOPIC,
    )
    producer = KafkaProducerWrapper(bootstrap_servers=KAFKA_BOOTSTRAP)
    db_path = Path(tempfile.mkdtemp()) / "test.db"
    db_manager = DatabaseManager(str(db_path))
    validator = ImageValidator()
    ollama_client = OllamaClient(endpoint="http://localhost:11434", model="gemma3:4b")
    dedup_store = DeduplicationStore("data/dedup_test.db")
    dlq_handler = DLQHandler(producer, DLQ_TOPIC)

    retry_manager = RetryManager(max_retries=1, initial_delay=0.1, backoff_factor=1.5)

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

    # Run the worker once
    await safe_process()

    # Verify that a result was produced
    msg = cons.poll(5.0)
    assert msg is not None and not msg.error()
    payload = json.loads(msg.value().decode("utf-8"))
    assert "task_id" in payload
    assert payload["task_id"] == "test-task-123"

    # Verify database entry
    rows = db_manager.execute_query("SELECT * FROM ai_analysis_results")
    assert len(rows) > 0

    consumer.close()
    prod.flush()
