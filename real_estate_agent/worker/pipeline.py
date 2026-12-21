import base64
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from statistics import mean

import httpx

from core.kafka_utils import parse_and_validate
from core.reliability.dlq_handler import DLQHandler
from core.reliability.retry_manager import RetryManager
from core.scoring_engine import ScoringEngine
from real_estate_agent.core.image_validator import ImageValidator

from .schemas import AnalysisResult, KafkaMetadataHeaders


class Worker:
    def __init__(self, producer, prefix, agent, store):
        self.producer = producer
        self.prefix = prefix
        self.agent = agent
        self.store = store
        self.retry = RetryManager(max_retries=2)
        self.dlq = DLQHandler(producer, prefix + ".analysis.dlq")

    async def infer(self, data):
        result = await self.agent.run(base64.b64encode(data).decode())
        return AnalysisResult.model_validate(result)

    async def process_message(self, msg, consumer):
        try:
            meta, data = parse_and_validate(msg, image=True)
            if meta.model_name != self.agent.client.model_name:
                raise ValueError("Unexpected model")
            quality = ImageValidator().validate(data)
            if not quality.valid:
                raise ValueError(quality.error_message)
        except ValueError as exc:
            self.dlq.send_to_dlq(
                {"key": (msg.key() or b"").decode(errors="replace")}, str(exc)
            )
        else:
            if not self.store.exists(meta.task_id):
                try:
                    result = await self.retry.retry(self.infer)(data)
                except (ValueError, httpx.HTTPError, TimeoutError) as exc:
                    self.dlq.send_to_dlq(
                        {
                            "task_id": meta.task_id,
                            "attempts": self.retry.max_retries + 1,
                        },
                        str(exc),
                        meta.wire(),
                    )
                else:
                    self.producer.publish(
                        self.prefix + ".analysis.done",
                        meta.task_id,
                        {"task_id": meta.task_id, **result.model_dump()},
                        meta.wire(),
                    )
                    self.store.add(meta.task_id)
        consumer.commit(msg)


class TaskStore:
    """Only the owner of the property database maps task keys to local imagery."""

    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as c, c:
            c.execute("""CREATE TABLE IF NOT EXISTS vision_tasks(
                task_id TEXT PRIMARY KEY, imagery_id INTEGER NOT NULL, digest TEXT NOT NULL,
                year INTEGER NOT NULL, model TEXT NOT NULL, analysis_id INTEGER)""")

    def enqueue(self, imagery_id, producer, prefix, model):
        with closing(sqlite3.connect(self.path)) as c, c:
            row = c.execute(
                "SELECT year,image_path FROM property_imagery WHERE id=?", (imagery_id,)
            ).fetchone()
            if not row:
                raise ValueError("Unknown imagery")
            year, path = row
            data = Path(path).read_bytes()
            digest = sha256(data).hexdigest()
            task = sha256(
                f"{imagery_id}:{year}:{digest}:{model}:1".encode()
            ).hexdigest()
            meta = KafkaMetadataHeaders(
                schema_version="1",
                task_id=task,
                image_year=year,
                image_format="jpeg",
                image_sha256=digest,
                model_name=model,
                prompt_version="1",
                retry_count=0,
                created_at=datetime.now(UTC),
            )
            c.execute(
                "INSERT OR IGNORE INTO vision_tasks VALUES(?,?,?,?,?,NULL)",
                (task, imagery_id, digest, year, model),
            )
        producer.publish(prefix + ".image.ready", task, data, meta.wire())
        return task

    def persist(self, msg):
        meta, result = parse_and_validate(msg)
        with closing(sqlite3.connect(self.path)) as c, c:
            c.execute("BEGIN IMMEDIATE")
            row = c.execute(
                """SELECT t.imagery_id,t.analysis_id,i.image_path FROM vision_tasks t
                JOIN property_imagery i ON i.id=t.imagery_id AND i.year=t.year
                WHERE t.task_id=? AND t.digest=? AND t.year=? AND t.model=?""",
                (meta.task_id, meta.image_sha256, meta.image_year, meta.model_name),
            ).fetchone()
            if not row:
                raise ValueError("Unmatched task")
            imagery, existing, path = row
            if existing:
                return existing
            if sha256(Path(path).read_bytes()).hexdigest() != meta.image_sha256:
                raise ValueError("Imagery replaced since dispatch")
            observations = result.observations
            score = ScoringEngine(None).calculate_maintenance_score(
                result.model_dump()["observations"]
            )
            aid = c.execute(
                """INSERT INTO ai_analysis_results(imagery_id,overall_score,confidence,model_name)
                  VALUES(?,?,?,?)""",
                (
                    imagery,
                    score,
                    mean(o.confidence for o in observations),
                    meta.model_name,
                ),
            ).lastrowid
            c.executemany(
                """INSERT INTO condition_observations(analysis_id,category,condition,evidence_description,visibility_status,confidence)
                VALUES(?,?,?,?,?,?)""",
                [
                    (
                        aid,
                        o.category,
                        o.condition,
                        o.evidence,
                        "review" if o.requires_manual_review else "visible",
                        o.confidence,
                    )
                    for o in observations
                ],
            )
            c.execute(
                "UPDATE vision_tasks SET analysis_id=? WHERE task_id=?",
                (aid, meta.task_id),
            )
            return aid

    def consume(self, msg, consumer, dlq):
        try:
            self.persist(msg)
        except ValueError as exc:
            dlq.send_to_dlq(
                {"key": (msg.key() or b"").decode(errors="replace")}, str(exc)
            )
        consumer.commit(msg)
