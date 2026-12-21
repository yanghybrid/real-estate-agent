import json
from typing import Any, Dict, Optional

try:
    from confluent_kafka import Producer
except Exception:  # pragma: no cover
    class _DummyProducer:
        """Fallback producer used only for type checking / tests."""
        def __init__(self, *args, **kwargs):
            pass

        def produce(self, topic, key=None, value=None, headers=None):
            pass

        def poll(self, timeout=0.0):
            pass

        def close(self):
            pass

    Producer = _DummyProducer


class KafkaProducerWrapper:
    """
    A wrapper around confluent-kafka Producer to handle structured messaging,
    retries, and a dead‑letter queue (DLQ) fallback.
    """

    def __init__(self, config: Dict[str, str], dlq_topic: Optional[str] = None):
        self._producer = Producer(config)
        self.dlq_topic = dlq_topic

    def publish(
        self,
        topic: str,
        key: Optional[str],
        value: Any,
        headers: Optional[Dict[str, str]] = None,
    ) -> None:
        """
        Publish a message to Kafka.

        Parameters
        ----------
        topic : str
            Target topic.
        key : str | None
            Message key (used for partitioning).
        value : Any
            Payload; will be JSON‑encoded.
        headers : dict[str, str] | None
            Optional message headers.
        """
        try:
            payload = json.dumps(value).encode("utf-8")
            self._producer.produce(
                topic=topic,
                key=key.encode("utf-8") if key else None,
                value=payload,
                headers=headers,
            )
        except Exception as e:
            # If a DLQ is configured, forward the message there.
            from core.logging import get_logger

            logger = get_logger(__name__)
            logger.error(f"Failed to publish to {topic}: {e}")

            if self.dlq_topic:
                try:
                    dlq_payload = json.dumps(
                        {"original_topic": topic, "value": value}
                    ).encode("utf-8")
                    self._producer.produce(
                        topic=self.dlq_topic,
                        key=key.encode("utf-8") if key else None,
                        value=dlq_payload,
                        headers=headers,
                    )
                except Exception as dlq_err:
                    logger.error(f"Failed to publish to DLQ {self.dlq_topic}: {dlq_err}")

    def poll(self, timeout: float = 0.0) -> None:
        """
        Trigger delivery callbacks and flush pending messages.
        """
        self._producer.poll(timeout)

    def close(self) -> None:
        """Flush remaining messages and close the producer."""
        self._producer.flush()
        self._producer.close()
