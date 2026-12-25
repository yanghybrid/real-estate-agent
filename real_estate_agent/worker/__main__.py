import argparse
import asyncio
import json
import os
from contextlib import ExitStack, closing
from pathlib import Path
from threading import Event

from agents.vision_agent import VisionAgent
from core.ollama.client import OllamaClient
from core.reliability.dedup_store import DeduplicationStore
from core.reliability.dlq_handler import DLQHandler
from core.reliability.heartbeat_service import HeartbeatService
from core.reliability.shutdown_handler import GracefulShutdownHandler

from .kafka_consumer import KafkaConsumerWrapper
from .kafka_producer import KafkaProducerWrapper
from .pipeline import TaskStore, Worker


async def run(args):
    stop = Event()
    GracefulShutdownHandler(stop.set)
    config = json.loads(Path(args.config).read_text()) if args.config else {}
    prefix = args.prefix
    with ExitStack() as stack:
        producer = stack.enter_context(
            closing(KafkaProducerWrapper(args.broker, config))
        )
        if args.action != "run":
            if not args.db or not Path(args.db).is_file():
                raise ValueError("Provide --db with an existing property database")
            tasks = TaskStore(args.db)
        if args.action == "publish":
            if not args.ids:
                raise ValueError("Specify imagery IDs")
            for i in args.ids:
                if stop.is_set():
                    break
                print(tasks.enqueue(i, producer, prefix, args.model))
            return
        working = args.action == "run"
        topic = prefix + (".image.ready" if working else ".analysis.done")
        consumer = stack.enter_context(
            closing(
                KafkaConsumerWrapper(
                    args.broker, prefix + "." + args.action, [topic], config
                )
            )
        )
        if working:
            store = stack.enter_context(closing(DeduplicationStore(args.dedup)))
            worker = Worker(
                producer,
                prefix,
                VisionAgent(OllamaClient(args.ollama, args.model, 180)),
                store,
            )
            heartbeat = HeartbeatService(producer, prefix + ".worker.heartbeat")
            heartbeat.start()
            stack.callback(heartbeat.stop)
        else:
            dlq = DLQHandler(producer, prefix + ".analysis.dlq")
        while not stop.is_set():
            msg = consumer.poll()
            if msg is not None:
                if working:
                    await worker.process_message(msg, consumer)
                else:
                    tasks.consume(msg, consumer, dlq)


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "action", choices=["run", "publish", "results"], nargs="?", default="run"
    )
    p.add_argument("ids", nargs="*", type=int)
    p.add_argument(
        "--broker", default=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    )
    p.add_argument("--config", default=os.getenv("KAFKA_CONFIG_FILE"))
    p.add_argument("--prefix", default="property")
    p.add_argument("--db")
    p.add_argument("--dedup", default="data/dedup.db")
    p.add_argument("--model", default="gemma3:4b")
    p.add_argument("--ollama", default="http://127.0.0.1:11434")
    asyncio.run(run(p.parse_args()))


if __name__ == "__main__":
    main()
