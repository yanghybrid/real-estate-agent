from confluent_kafka import Consumer, KafkaException


class KafkaConsumerWrapper:
    def __init__(self, bootstrap_servers, group_id, topics, config=None):
        self.consumer = Consumer(
            {
                **(config or {}),
                "bootstrap.servers": bootstrap_servers,
                "group.id": group_id,
                "enable.auto.commit": False,
                "enable.auto.offset.store": False,
                "auto.offset.reset": "earliest",
                "max.poll.interval.ms": 1200000,
            }
        )
        self.consumer.subscribe(topics)

    def poll(self, timeout=1):
        msg = self.consumer.poll(timeout)
        if msg is not None and msg.error():
            raise KafkaException(msg.error())
        return msg

    def commit(self, msg):
        for partition in self.consumer.commit(message=msg, asynchronous=False):
            if partition.error:
                raise KafkaException(partition.error)

    def close(self):
        self.consumer.close()

    @staticmethod
    def parse_headers(headers):
        result = {}
        for key, value in headers or []:
            if key in result or value is None:
                raise ValueError("Duplicate or null header")
            result[key] = value.decode() if isinstance(value, bytes) else value
        return result
