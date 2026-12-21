import os

import pytest

from scripts.benchmark_worker import benchmark


@pytest.mark.integration
@pytest.mark.asyncio
async def test_full_worker_pipeline():
    if not os.getenv("KAFKA_TEST_BROKER"):
        pytest.skip("Set KAFKA_TEST_BROKER and KAFKA_TEST_JPEG for real Kafka + Gemma")
    stats = await benchmark(
        os.environ["KAFKA_TEST_BROKER"], [os.environ["KAFKA_TEST_JPEG"]]
    )
    assert stats["observations"] > 0
    assert stats["images_per_minute"] > 0


@pytest.mark.integration
def test_cli_heartbeat_dlq_offset_shutdown(tmp_path):
    import json
    import subprocess
    import sys
    from contextlib import closing
    from uuid import uuid4

    from confluent_kafka import TopicPartition
    from confluent_kafka.admin import AdminClient, NewTopic

    from real_estate_agent.worker.kafka_consumer import KafkaConsumerWrapper
    from real_estate_agent.worker.kafka_producer import KafkaProducerWrapper
    from scripts.benchmark_worker import receive

    broker = os.getenv("KAFKA_TEST_BROKER")
    if not broker:
        pytest.skip("Set KAFKA_TEST_BROKER to exercise worker CLI")
    prefix = "cli." + uuid4().hex
    heartbeat, ready, dlq = [
        prefix + s for s in (".worker.heartbeat", ".image.ready", ".analysis.dlq")
    ]
    admin = AdminClient({"bootstrap.servers": broker})
    for f in admin.create_topics(
        [
            NewTopic(t, 1, 1, config={"retention.ms": "3600000"})
            for t in (heartbeat, ready, dlq)
        ],
        request_timeout=20,
    ).values():
        f.result()
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "real_estate_agent.worker",
            "run",
            "--prefix",
            prefix,
            "--broker",
            broker,
            "--dedup",
            str(tmp_path / "worker.db"),
        ]
    )
    try:
        with closing(
            KafkaConsumerWrapper(broker, prefix + ".health", [heartbeat])
        ) as health:
            assert json.loads(receive(health).value())["status"] == "alive"
        with closing(KafkaProducerWrapper(broker)) as producer:
            producer.publish(ready, "invalid", b"broken")
        with closing(KafkaConsumerWrapper(broker, prefix + ".errors", [dlq])) as errors:
            msg = errors.poll(30)
            assert msg and json.loads(msg.value())["original"]["key"] == "invalid"
    finally:
        proc.terminate()
        assert proc.wait(timeout=40) == 0
    with closing(KafkaConsumerWrapper(broker, prefix + ".run", [ready])) as reader:
        assert (
            reader.consumer.committed([TopicPartition(ready, 0)], timeout=10)[0].offset
            == 1
        )
