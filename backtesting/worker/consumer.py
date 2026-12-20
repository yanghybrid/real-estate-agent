import logging
from typing import Optional, Tuple, Dict, Any
from confluent_kafka import Consumer, KafkaError, TopicPartition
from worker.schemas import KafkaMetadataHeaders

logger = logging.getLogger(__name__)

class KafkaConsumerWrapper:
    """
    A wrapper around confluent-kafka Consumer to handle manual offset 
    management and header parsing.
    """
    def __init__(self, config: Dict[str, Any], topic: str):
        # Ensure auto.commit is False as per requirements
        config['enable.auto.commit'] = False
        self.consumer = Consumer(config)
        self.topic = topic
        self.consumer.subscribe([self.topic])

    def poll_task(self, timeout: float = 1.0) -> Optional[Tuple[str, bytes, KafkaMetadataHeaders]]:
        """
        Polls for a new message and parses it into (task_id, image_bytes, headers).
        """
        msg = self.consumer.poll(timeout)

        if msg is None:
            return None

        if msg.error():
            if msg.error().code() == KafkaError._PARTITION_EOF:
                return None
            else:
                logger.error("Consumer error", error=msg.error())
                return None

        # 1. Extract Task ID from Key
        task_id = msg.key().decode('utf-8') if msg.key() else "unknown"

        # 2. Extract Image Data (Raw Binary)
        image_bytes = msg.value()
        if not image_bytes:
            logger.warning("Received empty message payload", task_id=task_id)
            return None

        # 3. Parse Headers
        headers_dict = {}
        if msg.headers():
            for key, value in msg.headers():
                if value is not None:
                    headers_dict[key] = value.decode('utf-8')

        try:
            # Validate headers against our Pydantic schema
            # Note: We need to handle datetime conversion for 'created_at' 
            # if it comes as a string from Kafka headers.
            from datetime import datetime, timezone
            
            processed_headers = headers_dict.copy()
            if "created_at" in processed_headers:
                try:
                    # Expecting ISO-8601 format
                    processed_headers["created_at"] = datetime.fromisoformat(
                        processed_headers["created_at"].replace("Z", "+00:00")
                    )
                except ValueError:
                    logger.error("Invalid created_at header format", value=processed_headers["created_at"])
            
            # Convert numeric strings to actual types for Pydantic validation
            if "image_year" in processed_headers:
                processed_headers["image_year"] = int(processed_headers["image_year"])
            if "retry_count" in processed_headers:
                processed_headers["retry_count"] = int(processed_headers["retry_count"])

            validated_headers = KafkaMetadataHeaders(**processed_headers)
            return task_id, image_bytes, validated_headers

        except Exception as e:
            logger.error("Failed to parse Kafka headers", error=str(e), headers=headers_dict)
            # We return None so the worker doesn't attempt to process a malformed message
            return None

    def commit(self, msg):
        """Manually commit the offset of the provided message."""
        try:
            self.consumer.commit(msg)
        except Exception as e:
            logger.error("Failed to commit offset", error=str(e))

    def close(self):
        """Graceful shutdown of consumer."""
        self.consumer.close()
