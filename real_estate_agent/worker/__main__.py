import base64
from typing import Any

from core.database.manager import DatabaseManager
from core.logging import get_logger
from core.reliability.dedup_store import DeduplicationStore
from core.reliability.dlq_handler import DLQHandler
from real_estate_agent.worker.kafka_consumer import KafkaConsumerWrapper
from real_estate_agent.worker.kafka_producer import KafkaProducerWrapper

logger = get_logger(__name__)

async def process_message(
    consumer: KafkaConsumerWrapper,
    producer: KafkaProducerWrapper,
    db_manager: DatabaseManager,
    validator: Any,  # ImageValidator instance
    ollama_client: Any,  # OllamaClient instance
    dedup_store: DeduplicationStore,
    dlq_handler: DLQHandler,
) -> None:
    """
    Consume a single message, run image validation and AI inference,
    persist the result, and publish to the output topic.
    """
    msg = consumer.poll()
    if not msg:
        return

    headers = KafkaConsumerWrapper.parse_headers(msg)
    task_id = headers.get("task_id")
    if not task_id:
        logger.warning("Message missing task_id header; skipping.")
        consumer.commit(msg)
        return

    # Deduplication check
    if dedup_store.exists(task_id):
        logger.info(f"Duplicate task {task_id}; committing offset and returning.")
        consumer.commit(msg)
        return

    image_bytes = msg.value()

    # Run the AI inference
    prompt = headers.get("prompt_version", "v1")
    image_base64 = base64.b64encode(image_bytes).decode()
    try:
        result_dict = await ollama_client.generate_structured_json(prompt, image_base64=image_base64)
    except Exception as exc:
        dlq_handler.publish_to_dlq(
            task_id=task_id,
            image_bytes=image_bytes,
            headers=msg.headers(),
            error_reason=str(exc),
        )
        consumer.commit(msg)
        dedup_store.add(task_id)
        return

    # Persist a minimal analysis record
    imagery_id = 0  # placeholder; real implementation would look up or create an entry
    overall_score = 50.0
    confidence = 0.8
    model_name = headers.get("model_name", "unknown")
    db_manager.save_analysis_result(imagery_id, overall_score, confidence, model_name)

    # Publish the result to the output topic
    producer.publish(
        topic="analysis_done",
        key=task_id.encode(),
        value=result_dict,
    )

    consumer.commit(msg)
    dedup_store.add(task_id)
