import logging
import threading
import time
import uuid

from real_estate_agent.worker.kafka_producer import KafkaProducerWrapper


class HeartbeatService:
    """
    Periodically publishes a heartbeat message to a configured topic.
    """

    def __init__(
        self,
        producer: KafkaProducerWrapper,
        topic: str,
        interval_seconds: int = 30,
    ) -> None:
        """
        Parameters
        ----------
        producer : KafkaProducerWrapper
            Producer used for all outbound Kafka traffic.
        topic : str
            Topic to publish heartbeats on.
        interval_seconds : int, optional
            How often (in seconds) to send a heartbeat. Defaults to 30.
        """
        self.producer = producer
        self.topic = topic
        self.worker_id = uuid.uuid4().hex
        self.interval = interval_seconds
        self._stop_event = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        """Start the background heartbeat thread."""
        if not self.thread.is_alive():
            self.thread.start()

    def _run(self) -> None:
        while not self._stop_event.is_set():
            heartbeat_payload: dict[str, str] = {
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "status": "alive",
                "worker_id": self.worker_id,
            }
            try:
                self.producer.publish(
                    topic=self.topic, key=self.worker_id, value=heartbeat_payload
                )
            except Exception:
                logging.getLogger(__name__).exception("Heartbeat delivery failed")
            # Sleep for the configured interval or until stopped
            self._stop_event.wait(self.interval)

    def stop(self) -> None:
        """Signal the heartbeat thread to terminate and wait for it."""
        self._stop_event.set()
        self.thread.join()
