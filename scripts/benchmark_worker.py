"""Run from repository root with python -m scripts.benchmark_worker."""

import argparse
import asyncio
import json
from contextlib import ExitStack, closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from uuid import uuid4

from confluent_kafka.admin import AdminClient, NewTopic

from agents.vision_agent import VisionAgent
from core.database.manager import DatabaseManager
from core.ollama.client import OllamaClient
from core.reliability.dedup_store import DeduplicationStore
from core.reliability.dlq_handler import DLQHandler
from real_estate_agent.worker.kafka_consumer import KafkaConsumerWrapper
from real_estate_agent.worker.kafka_producer import KafkaProducerWrapper
from real_estate_agent.worker.pipeline import TaskStore, Worker


def receive(client):
    end = monotonic() + 60
    while monotonic() < end:
        msg = client.poll()
        if msg is not None:
            if msg.topic().endswith(".dlq"):
                raise RuntimeError(msg.value())
            return msg
    raise TimeoutError("No Kafka message")


async def benchmark(broker, paths, model="gemma3:4b", ollama="http://127.0.0.1:11434"):
    prefix = "bench." + uuid4().hex
    ready, done, dlq = [
        prefix + s for s in (".image.ready", ".analysis.done", ".analysis.dlq")
    ]
    admin = AdminClient({"bootstrap.servers": broker})
    for future in admin.create_topics(
        [
            NewTopic(t, 1, 1, config={"retention.ms": "3600000"})
            for t in (ready, done, dlq)
        ],
        request_timeout=20,
    ).values():
        future.result()
    with TemporaryDirectory() as root, ExitStack() as stack:
        db = DatabaseManager(str(Path(root) / "bench.db"))
        tasks = TaskStore(db.db_path)
        store = stack.enter_context(closing(DeduplicationStore(Path(root) / "seen.db")))
        producer = stack.enter_context(closing(KafkaProducerWrapper(broker)))
        jobs = stack.enter_context(
            closing(KafkaConsumerWrapper(broker, prefix + ".worker", [ready]))
        )
        results = stack.enter_context(
            closing(KafkaConsumerWrapper(broker, prefix + ".results", [done, dlq]))
        )
        worker = Worker(
            producer, prefix, VisionAgent(OllamaClient(ollama, model, 180)), store
        )
        elapsed = []
        for path in paths:
            year = int(Path(path).stem.split("_")[-1])
            i = db.execute_non_query(
                "INSERT INTO property_imagery(year,image_path) VALUES(?,?)",
                (year, str(path)),
            )
            start = monotonic()
            task = tasks.enqueue(i, producer, prefix, model)
            job = receive(jobs)
            if job.value() != Path(path).read_bytes():
                raise RuntimeError("JPEG changed in transit")
            await worker.process_message(job, jobs)
            result = receive(results)
            tasks.consume(result, results, DLQHandler(producer, dlq))
            elapsed.append(monotonic() - start)
            tasks.persist(result)
            rows = db.execute_query(
                "SELECT overall_score FROM ai_analysis_results WHERE imagery_id=?", (i,)
            )
            if (
                len(rows) != 1
                or not store.exists(task)
                or result.key() != task.encode()
            ):
                raise RuntimeError("Persistence or deduplication failed")
        return {
            "seconds": elapsed,
            "images_per_minute": 60 * len(paths) / sum(elapsed),
            "observations": db.execute_query(
                "SELECT count(*) n FROM condition_observations"
            )[0]["n"],
        }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--broker", required=True)
    p.add_argument("paths", nargs="+")
    print(json.dumps(asyncio.run(benchmark(**vars(p.parse_args())))))
