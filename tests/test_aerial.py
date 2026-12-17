import base64
from io import BytesIO
from unittest.mock import AsyncMock

import pytest
from PIL import Image
from pydantic import ValidationError

from agents.vision_agent import VisionAgent
from core.aerial import MODEL, create_engine, pending, rankings
from core.database.manager import DatabaseManager
from core.image_utils import ImageUtils
from providers.registry import registry


def jpeg():
    output = BytesIO()
    Image.new("RGB", (256, 256), "white").save(output, "JPEG")
    return output.getvalue()


def test_neighbor_mask(tmp_path):
    path = tmp_path / "test.jpg"
    path.write_bytes(jpeg())
    data = ImageUtils.parcel_image(str(path), "POLYGON ((0 0, 0 .001, .001 .001, .001 0, 0 0))")
    with Image.open(BytesIO(base64.b64decode(data))) as masked:
        assert masked.getpixel((0, 0))[0] < 150
        assert masked.getpixel((128, 128))[0] > 240
    assert path.read_bytes() == jpeg()
    assert not ImageUtils.validate_image_content(jpeg()[:200])


@pytest.mark.asyncio
async def test_year_cache_ranking_and_resume(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(registry, "_providers", {})
    db = DatabaseManager(str(tmp_path / "test.db"))
    engine = create_engine(db)
    provider = registry.get("Cupertino Aerial 2024")
    fetch = AsyncMock(return_value=jpeg())
    monkeypatch.setattr(provider, "fetch_image", fetch)
    for apn in ("a", "b", "c"):
        pid = db.execute_non_query("INSERT INTO properties(apn, jurisdiction) VALUES (?, 'Cupertino')", (apn,))
        db.execute_non_query("INSERT INTO parcels(property_id, geometry) VALUES (?, 'POINT (-122 37)')", (pid,))
    assert pending(db, 2024, 2) == [1, 2]
    client = AsyncMock()
    client.model_name = MODEL
    engine.ollama_client = client
    for pid, condition in [(1, "Severe"), (2, "Poor"), (1, "Good"), (3, None)]:
        client.generate_structured_json.return_value = {"observations": [
            dict(category="Roof", condition=condition, evidence="Visible surface", confidence=0.8)
        ] if condition else []}
        result, = await engine.run_full_analysis_pipeline(pid, [2024])
        assert result["status"] == "success"
    assert fetch.await_count == 3
    assert pending(db, 2024, 5) == []
    assert pending(db, 2023, 5) == [1, 2, 3]
    rows = rankings(db, 2024)
    assert [r["property_id"] for r in rows] == [2, 1, 3]
    assert rows[-1]["score"] is None
    assert rankings(db, 2024, "other") == []
    assert (await engine.run_full_analysis_pipeline(1, [2025]))[0]["status"] == "failed"
    client.generate_structured_json.return_value = {"observations": [{"confidence": 2}]}
    with pytest.raises(ValidationError):
        await VisionAgent(client).run("image")
