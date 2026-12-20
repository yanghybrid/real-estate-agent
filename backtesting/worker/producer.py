import json
import logging
import structlog
from typing import Any, Dict, Optional
from confluent_kafka import Producer
from worker.schemas import AnalysisResult

logger = structlog.get_logger()

class KafkaProducerWrapper:
    """
    A wrapper around confluent-kafka Producer to handle structured 
    messaging for results, retries, and DLQ.
    """
    def __init__(self, config: Dict[str, Any], topics: Dict[str, str]):
        # Filter config to only include Kafka-related keys if necessary, 
        # but confluent-kafka expects a specific dict format.
        self.producer = Producer(config)
        self.topics = topics

    def _delivery_report(self, err, msg):
        """Callback for message delivery results."""
        if err is not None:
            logger.error("Message delivery failed", error=str(err), topic=msg.topic())
        else:
            logger.debug("Message delivered successfully", topic=msg.topic(), partition=msg.partition())

    def publish_result(self, result: AnalysisResult):
        """Publishes a successful analysis to the 'done' topic."""
        try:
            payload = result.model_dump_json()
            self.producer.produce(
                topic=self.topics["output"],
                key=result.task_id,
                value=payload,
                callback=self._delivery_report
            )
            # We don't flush here to allow for high throughput; 
            # the main loop will handle flushing/polling.
        except Exception as e:
            logger.error("Failed to publish result", error=str(e))
            raise

    def publish_to_retry(self, task_id: str, image_bytes: bytes, headers: Dict[str, str]):
        """Publishes a failed task to the retry topic."""
        try:
            # Increment retry count in headers if present
            current_retry = int(headers.get("retry_count", "0"))
            headers["retry_count"] = str(current_retry + 1)

            self.producer.produce(
                topic=self.topics["retry"],
                key=task_id,
                value=image_bytes,
                headers=[(k, v.encode('utf-8')) for k, v in headers.items()],
                callback=self._delivery_report
            )
            logger.info("Task sent to retry topic", task_id=task_id, retry_count=headers["retry_count"])
        except Exception as e:
            logger.error("Failed to publish to retry topic", error=str(e))
            raise

    def publish_to_dlq(self, task_id: str, image_bytes: bytes, headers: Dict[str, str], error_reason: str):
        """Publishes a permanently failed task to the DLQ."""
        try:
            headers["error_reason"] = error_reason
            self.producer.produce(
                topic=self.topics["dlq"],
                key=task_id,
                value=image_bytes,
                headers=[(k, v.encode('utf-8')) for k, v in headers.items()],
                callback=self._delivery_report
            )
            logger.error("Task sent to DLQ", task_id=task_id, reason=error_reason)
        except Exception as e:
            logger.error("Failed to publish to DLQ", error=str(e))
            raise

    def publish_heartbeat(self, topic: str, heartbeat_data: Dict[str, Any]):
        """Publishes worker health metrics."""
        try:
            self.producer.produce(
                topic=topic,
                value=json.dumps(heartbeat_data),
                callback=self._delivery_report
            )
        except Exception as e:
            logger.error("Failed to publish heartbeat", error=str(e))

    def poll(self, timeout: float = 0.0):
        """Serves delivery callbacks."""
        self.producer.poll(timeout)

    def flush(self, timeout: float = 10.0):
        """Ensures all messages are sent."""
        self.producer.flush(timeout)
