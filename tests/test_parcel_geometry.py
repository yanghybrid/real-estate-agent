from unittest.mock import AsyncMock

import pytest
from shapely.wkt import loads

from core.database.manager import DatabaseManager
from core.sync_engine import SyncEngine, parcel_wkt
from providers.registry import registry


def test_arcgis_rings_preserve_holes_and_disjoint_parcels():
    outer = [[0, 0], [0, 4], [4, 4], [4, 0], [0, 0]]
    hole = [[1, 1], [2, 1], [2, 2], [1, 2], [1, 1]]
    other = [[5, 0], [5, 1], [6, 1], [6, 0], [5, 0]]
    geometry = loads(parcel_wkt({"rings": [hole, outer, other]}))
    assert geometry.geom_type == "MultiPolygon"
    assert geometry.area == 16
    assert sum(len(part.interiors) for part in geometry.geoms) == 1


@pytest.mark.parametrize("raw", [None, {}, {"type": None}, {"rings": None}, {"x": None, "y": 2}])
def test_missing_geometry(raw):
    assert parcel_wkt(raw) is None


@pytest.mark.asyncio
async def test_resync_repairs_missing_geometry(temp_db_path, monkeypatch):
    db = DatabaseManager(temp_db_path)
    engine = SyncEngine(db)
    provider = AsyncMock()
    provider.name = "Test GIS"
    monkeypatch.setattr(registry, "get_by_type", lambda kind: {"gis": provider})
    record = {"apn": "parcel-a", "jurisdiction": "Cupertino"}
    provider.fetch_parcels.return_value = [record]
    await engine.sync_properties("Cupertino")
    property_id = db.execute_query("SELECT id FROM properties")[0]["id"]
    db.execute_non_query("INSERT INTO parcels (property_id) VALUES (?)", (property_id,))
    with pytest.raises(ValueError, match="No parcel geometry"):
        await engine.sync_imagery(property_id, 2024)
    record["_raw_geometry"] = {"type": "Point", "coordinates": [-122, 37]}
    await engine.sync_properties("Cupertino")
    await engine.sync_properties("Cupertino")
    rows = db.execute_query("SELECT geometry FROM parcels")
    assert len(rows) == 1
    assert loads(rows[0]["geometry"]).coords[0] == (-122, 37)


@pytest.mark.asyncio
async def test_wrapped_arcgis_response_and_normalized_wkt(temp_db_path, monkeypatch):
    from real_estate_agent.core.sync_engine import SyncEngine as PackageEngine

    assert PackageEngine is SyncEngine
    db = DatabaseManager(temp_db_path)
    provider = AsyncMock()
    provider.name = "Test GIS"
    monkeypatch.setattr(registry, "get_by_type", lambda kind: {"gis": provider})
    provider.fetch_parcels.return_value = {"features": [
        {"attributes": {"APN": "a"}, "geometry": {"x": 1, "y": 2}},
        {"apn": "b", "geometry": "POINT (3 4)"},
        {"attributes": {}},
    ]}
    stats = await PackageEngine(db).sync_properties("Cupertino")
    assert stats == {"created": 2, "errors": 1, "skipped": 0}
    rows = db.execute_query("SELECT geometry FROM parcels ORDER BY id")
    assert [row["geometry"] for row in rows] == ["POINT (1 2)", "POINT (3 4)"]
