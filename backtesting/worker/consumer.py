import logging
from typing import Optional, Tuple, Dict, Any
from confluent_kafka import Consumer, KafkaError, TopicPartition

# Corrected import – use the production schemas instead of a local copy
from real_estate_agent.worker.schemas import KafkaMetadataHeaders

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
        headers_dict: Dict[str, str] = {}
        if msg.headers():
            for key, value in msg.headers():
                if value is not None:
                    headers_dict[key] = value.decode('utf-8')

        try:
            # Validate headers against our Pydantic schema
            validated_headers = KafkaMetadataHeaders(**headers_dict)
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
