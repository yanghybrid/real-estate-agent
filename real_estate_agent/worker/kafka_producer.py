import json
from threading import Event

from confluent_kafka import KafkaException, Producer


class KafkaProducerWrapper:
    def __init__(self, bootstrap_servers, config=None):
        self.producer = Producer(
            {
                **(config or {}),
                "bootstrap.servers": bootstrap_servers,
                "enable.idempotence": True,
                "acks": "all",
                "delivery.timeout.ms": 30000,
            }
        )

    def publish(self, topic, key, value, headers=None):
        done = Event()
        errors = []

        def delivered(err, msg):
            if err:
                errors.append(err)
            done.set()

        payload = (
            value
            if isinstance(value, bytes)
            else json.dumps(value, allow_nan=False).encode()
        )
        self.producer.produce(
            topic, key=key, value=payload, headers=headers, on_delivery=delivered
        )
        while not done.is_set():
            self.producer.poll(0.1)
        if errors:
            raise KafkaException(errors[0])

    def close(self):
        if self.producer.flush(32):
            raise TimeoutError("Undelivered messages")
