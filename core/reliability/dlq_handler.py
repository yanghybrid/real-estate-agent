import json
from typing import Any, Dict, Optional

from confluent_kafka import Producer

from real_estate_agent.worker.kafka_producer import KafkaProducerWrapper


class DLQHandler:
    """
    Handles publishing failed messages to a dead‑letter queue (DLQ) topic.
    """

    def __init__(
        self,
        producer: KafkaProducerWrapper,
        dlq_topic: str,
    ) -> None:
        """
        Parameters
        ----------
        producer : KafkaProducerWrapper
            Producer used for all outbound Kafka traffic.
        dlq_topic : str
            Name of the DLQ topic where failed messages are sent.
        """
        self.producer = producer
        self.dlq_topic = dlq_topic

    def send_to_dlq(
        self,
        original_msg: Any,
        error_message: str,
        headers: Optional[Dict[str, str]] = None,
    ) -> None:
        """
        Publish a message to the DLQ with metadata about the failure.

        Parameters
        ----------
        original_msg : Any
            The original Kafka message payload (typically a dict).
        error_message : str
            Human‑readable description of why the message failed.
        headers : dict[str, str] | None, optional
            Optional headers to include in the DLQ record.
        """
        dlq_payload = {
            "original": original_msg,
            "error": error_message,
            "timestamp": self._current_timestamp(),
        }
        if headers:
            dlq_payload.update({"headers": headers})

        self.producer.publish(
            topic=self.dlq_topic,
            key=None,
            value=dlq_payload,
        )

    @staticmethod
    def _current_timestamp() -> str:
        import datetime

        return datetime.datetime.utcnow().isoformat(timespec="seconds") + "Z"
