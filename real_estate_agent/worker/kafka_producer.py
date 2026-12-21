import json
from typing import Any, Dict, Optional, Type

# Try to import the real confluent_kafka Producer.
# If unavailable (e.g., during tests), provide a lightweight stub.
try:
    from confluent_kafka import Producer
except Exception:  # pragma: no cover
    class _DummyProducer:
        """Fallback producer used only for type checking / tests."""
        def __init__(self, *args, **kwargs):
            pass

        def produce(self, *args, **kwargs):
            pass

        def poll(self, timeout=0.0):
            pass

        def flush(self, timeout=None):
            pass

        def close(self):
            pass

    Producer = _DummyProducer  # type: ignore


# Import BaseModel for schema validation
from pydantic import BaseModel


class KafkaProducerWrapper:
    """
    A wrapper around confluent-kafka Producer to handle structured messaging
    for results, retries, and DLQ.
    """

    def __init__(
        self,
        bootstrap_servers: str,
        **producer_kwargs: Any,
    ) -> None:
        """
        Initialize the producer.

        Parameters
        ----------
        bootstrap_servers : str
            Comma separated list of Kafka brokers.
        producer_kwargs : Any
            Additional keyword arguments passed to the underlying Producer.
        """
        self._producer = Producer(
            {
                "bootstrap.servers": bootstrap_servers,
                **producer_kwargs,
            }
        )

    def publish(
        self, 
        topic: str, 
        key: Optional[str], 
        value: Any, 
        schema: Optional[Type[Any]] = None
    ) -> None:
        """
        Publish a message to Kafka. Validates against schema if provided.

        Parameters
        ----------
        topic : str
            Target topic.
        key : str | None
            Message key for partitioning.
        value : Any
            Payload. If schema is provided, value must be compatible with schema.
        schema : Type[Any] | None
            Pydantic model for validation.
        """
        if schema:
            if isinstance(value, BaseModel):
                data = value.model_dump()
            elif isinstance(value, dict):
                # Validate and then dump
                data = schema(**value).model_dump()
            else:
                raise ValueError(f"Value must be a dict or a {schema.__name__} instance when schema is provided.")
        else:
            if isinstance(value, BaseModel):
                data = value.model_dump()
            elif isinstance(value, dict):
                data = value
            else:
                raise ValueError("Value must be a dictionary or a Pydantic model.")

        self._producer.produce(
            topic=topic,
            key=key.encode("utf-8") if key else None,
            value=json.dumps(data).encode("utf-8"),
            headers=[("content-type", b"application/json")],
        )
        # Ensure delivery
        self._producer.flush()

    def publish_heartbeat(self, topic: str, heartbeat_data: Dict[str, Any]) -> None:
        """
        Publish a heartbeat message to Kafka.

        Parameters
        ----------
        topic : str
            Target topic.
        heartbeat_data : dict
            Heartbeat payload.
        """
        self.publish(topic=topic, key="heartbeat", value=heartbeat_data)

    def poll(self, timeout: float = 0.0) -> None:
        """Poll for delivery reports."""
        self._producer.poll(timeout)

    def close(self) -> None:
        """Close the producer."""
        self._producer.flush()
        self._producer.close()
