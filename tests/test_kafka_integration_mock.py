import json
from unittest.mock import AsyncMock, Mock

import pytest
from PIL import Image

from core.database.manager import DatabaseManager
from core.reliability.dedup_store import DeduplicationStore
from real_estate_agent.core.image_validator import ImageValidator
from real_estate_agent.worker.pipeline import TaskStore, Worker


def message(call):
    _topic, key, data, headers = call.args
    msg = Mock()
    msg.key.return_value = key.encode()
    msg.value.return_value = (
        data if isinstance(data, bytes) else json.dumps(data).encode()
    )
    msg.headers.return_value = [(k, v.encode()) for k, v in headers.items()]
    return msg


@pytest.fixture
def setup(tmp_path):
    db = DatabaseManager(str(tmp_path / "test.db"))
    path = tmp_path / "image.jpg"
    Image.new("RGB", (512, 512), "green").save(path)
    i = db.execute_non_query(
        "INSERT INTO property_imagery(year,image_path) VALUES(?,?)", (2024, str(path))
    )
    tasks = TaskStore(db.db_path)
    producer = Mock()
    task = tasks.enqueue(i, producer, "test", "vision")
    job = message(producer.publish.call_args)
    assert job.value() == path.read_bytes()
    agent = Mock()
    agent.client.model_name = "vision"
    agent.run = AsyncMock(
        return_value={
            "observations": [
                {
                    "category": "Roof",
                    "condition": "Poor",
                    "confidence": 0.75,
                    "evidence": "damage",
                }
            ]
        }
    )
    store = DeduplicationStore(tmp_path / "seen.db")
    worker = Worker(producer, "test", agent, store)
    worker.retry.initial_delay = 0
    yield worker, job, task, tasks, db
    store.close()


@pytest.mark.asyncio
async def test_kafka_integration_mock(setup):
    w, job, task, tasks, db = setup
    c = Mock()
    await w.process_message(job, c)
    assert w.producer.publish.call_args.args[0] == "test.analysis.done"
    assert w.store.exists(task)
    result = message(w.producer.publish.call_args)
    await w.process_message(job, c)
    w.agent.run.assert_awaited_once()
    for _ in range(2):
        tasks.consume(result, c, w.dlq)
    assert c.commit.call_count == 4
    rows = db.execute_query("SELECT * FROM ai_analysis_results")
    assert len(rows) == 1 and rows[0]["overall_score"] == pytest.approx(15)
    assert (
        db.execute_query("SELECT * FROM condition_observations")[0][
            "evidence_description"
        ]
        == "damage"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("bad", [True, False])
async def test_failed_delivery_keeps_offset(setup, bad):
    w, job, task, _, _ = setup
    if bad:
        job.value.return_value = b"changed"
    w.producer.publish.side_effect = TimeoutError
    c = Mock()
    with pytest.raises(TimeoutError):
        await w.process_message(job, c)
    c.commit.assert_not_called()
    assert not w.store.exists(task)
    if bad:
        w.agent.run.assert_not_called()


@pytest.mark.asyncio
async def test_invalid_inference_retries_and_dead_letters(setup):
    w, job, task, _, _ = setup
    w.agent.run.return_value = {"observations": []}
    c = Mock()
    await w.process_message(job, c)
    assert w.agent.run.await_count == 3
    assert w.producer.publish.call_args.kwargs["topic"] == "test.analysis.dlq"
    c.commit.assert_called_once_with(job)
    assert not w.store.exists(task)


@pytest.mark.parametrize("color", ["blue", "black", "cyan"])
def test_missing_tile(tmp_path, color):
    img = Image.new("RGB", (512, 512), "green")
    img.paste(color, (50, 50, 200, 200))
    path = tmp_path / "tile.jpg"
    img.save(path)
    assert color in ImageValidator().validate(path).error_message


@pytest.mark.asyncio
async def test_result_for_replaced_file_is_quarantined(setup):
    from pathlib import Path

    w, job, _task, tasks, db = setup
    c = Mock()
    await w.process_message(job, c)
    result = message(w.producer.publish.call_args)
    Path(
        db.execute_query("SELECT image_path FROM property_imagery")[0]["image_path"]
    ).write_bytes(b"replacement")
    tasks.consume(result, c, w.dlq)
    assert w.producer.publish.call_args.kwargs["topic"] == "test.analysis.dlq"
    assert not db.execute_query("SELECT * FROM ai_analysis_results")
    c.commit.assert_called_with(result)


@pytest.mark.asyncio
async def test_storage_failure_does_not_commit(setup):
    import sqlite3

    w, job, _task, tasks, db = setup
    c = Mock()
    await w.process_message(job, c)
    result = message(w.producer.publish.call_args)
    db.execute_non_query("DROP TABLE condition_observations")
    with pytest.raises(sqlite3.OperationalError):
        tasks.consume(result, c, w.dlq)
    assert not db.execute_query("SELECT * FROM ai_analysis_results")
    c.commit.assert_called_once_with(job)
