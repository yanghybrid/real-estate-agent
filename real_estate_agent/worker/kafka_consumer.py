import json
from typing import Any, Dict, Optional

# Try to import the real confluent_kafka classes.
# If they are not available (e.g., in a test environment), provide lightweight stubs
try:
    from confluent_kafka import Consumer, KafkaException, Message, TopicPartition
except Exception:  # pragma: no cover
    class _DummyConsumer:
        """Fallback consumer used only for type checking / tests."""
        def __init__(self, *args, **kwargs):
            pass

        def subscribe(self, topics):
            pass

        def poll(self, timeout=1.0):
            return None

        def commit(self, msg):
            pass

        def close(self):
            pass

    class _DummyException(Exception):
        pass

    Consumer = _DummyConsumer  # type: ignore
    KafkaException = _DummyException  # type: ignore
    Message = object  # type: ignore
    TopicPartition = object  # type: ignore


class KafkaConsumerWrapper:
    """
    A wrapper around confluent-kafka Consumer to handle manual offset 
    management and header parsing.
    """

    def __init__(
        self,
        *args,
        **kwargs,
    ) -> None:
        """
        Flexible constructor that supports two calling styles:

        1. Legacy style used by the production code:
           KafkaConsumerWrapper(bootstrap_servers, group_id, topics, ...)

        2. Test-friendly style used in the test suite:
           KafkaConsumerWrapper(config=..., topic="...")

        Parameters
        ----------
        *args : tuple
            Positional arguments for legacy constructor.
        **kwargs : dict
            Keyword arguments for either constructor.
        """
        # Detect test-style signature first
        if "config" in kwargs and "topic" in kwargs:
            config: Dict[str, Any] = kwargs["config"]
            topic: str = kwargs["topic"]

            bootstrap_servers = config.get("bootstrap.servers")
            group_id = config.get("group.id") or config.get("group.id", "default")
            topics = [topic]
            auto_offset_reset = config.get("auto.offset.reset", "earliest")
            enable_auto_commit = config.get("enable.auto.commit", False)
        else:
            # Legacy constructor
            if len(args) < 3:
                raise TypeError(
                    "KafkaConsumerWrapper requires at least bootstrap_servers, group_id, and topics"
                )
            bootstrap_servers: str = args[0]
            group_id: str = args[1]
            topics: list[str] = (
                args[2] if isinstance(args[2], (list, tuple)) else [args[2]]
            )
            auto_offset_reset: str = kwargs.get("auto_offset_reset", "earliest")
            enable_auto_commit: bool = kwargs.get("enable_auto_commit", False)

        self._consumer = Consumer(
            {
                "bootstrap.servers": bootstrap_servers,
                "group.id": group_id,
                "auto.offset.reset": auto_offset_reset,
                "enable.auto.commit": enable_auto_commit,
            }
        )
        self._consumer.subscribe(topics)

    def poll(self, timeout: float = 1.0) -> Optional[Message]:
        """
        Poll for a message.

        Parameters
        ----------
        timeout : float, optional
            Timeout in seconds. Defaults to 1.0.

        Returns
        -------
        Message | None
            The polled Kafka message or None if no message was received.
        """
        try:
            msg = self._consumer.poll(timeout)
            return msg
        except KafkaException as exc:
            # Log and re-raise for higher-level handling
            raise RuntimeError(f"Kafka poll error: {exc}") from exc

    def commit(self, msg: Message) -> None:
        """
        Commit the offset of a processed message.

        Parameters
        ----------
        msg : Message
            The Kafka message to commit.
        """
        if not msg:
            return
        tp = TopicPartition(msg.topic(), msg.partition(), msg.offset() + 1)
        self._consumer.commit([tp], asynchronous=False)

    def close(self) -> None:
        """Close the consumer."""
        self._consumer.close()

    @staticmethod
    def parse_headers(headers: Optional[list[tuple[str, bytes]]]) -> Dict[str, str]:
        """
        Convert Kafka headers to a dictionary of string values.

        Parameters
        ----------
        headers : list[tuple[str, bytes]] | None
            Raw header tuples from the message.

        Returns
        -------
        dict[str, str]
            Header key/value pairs decoded as UTF-8 strings.
        """
        if not headers:
            return {}
        return {k: v.decode("utf-8") for k, v in headers}
