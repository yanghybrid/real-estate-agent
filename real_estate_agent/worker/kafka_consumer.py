import json
from typing import Any, Dict, Optional

from confluent_kafka import Consumer, KafkaException, Message, TopicPartition


class KafkaConsumerWrapper:
    """
    A wrapper around confluent-kafka Consumer to handle manual offset
    management and header parsing.
    """

    def __init__(
        self,
        bootstrap_servers: str,
        group_id: str,
        topics: list[str],
        auto_offset_reset: str = "earliest",
        enable_auto_commit: bool = False,
        **consumer_kwargs: Any,
    ) -> None:
        """
        Initialize the consumer.

        Parameters
        ----------
        bootstrap_servers : str
            Comma separated list of Kafka brokers.
        group_id : str
            Consumer group id.
        topics : list[str]
            Topics to subscribe to.
        auto_offset_reset : str, optional
            Offset reset policy. Defaults to "earliest".
        enable_auto_commit : bool, optional
            Disable automatic commit for manual control. Defaults to False.
        consumer_kwargs : Any
            Additional keyword arguments passed to the underlying Consumer.
        """
        self._consumer = Consumer(
            {
                "bootstrap.servers": bootstrap_servers,
                "group.id": group_id,
                "auto.offset.reset": auto_offset_reset,
                "enable.auto.commit": enable_auto_commit,
                **consumer_kwargs,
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
