import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import geopandas as gpd
import httpx
import pytest
from shapely.geometry import Point

from providers.base import ProviderMetadata
from providers.gis_cupertino import CupertinoGISProvider
from providers.registry import registry


def test_provider_registration():
    """Sync test for provider registration and retrieval."""
    registry.clear()
    metadata = ProviderMetadata(
        name="CupertinoGIS",
        provider_type="gis",
        base_url="https://gis.cupertino.org/cupgis/rest/services/Public/Parcels/MapServer",
    )
    provider = CupertinoGISProvider(metadata)
    registry.register(provider)

    assert registry.get("CupertinoGIS") == provider
    assert "CupertinoGIS" in registry.list_all()


def test_provider_type_filtering():
    """Sync test for filtering providers by type."""
    registry.clear()
    metadata = ProviderMetadata(
        name="G1", provider_type="gis", base_url="https://test.com"
    )
    provider = CupertinoGISProvider(metadata)
    registry.register(provider)

    gis_providers = registry.get_by_type("gis")
    assert len(gis_providers) == 1
    assert "G1" in gis_providers


def test_mock_provider_logic():
    """
    Sync test for provider methods using asyncio.run to bypass
    the requirement for the pytest-asyncio plugin.
    """
    registry.clear()
    metadata = ProviderMetadata(
        name="CupertinoGIS",
        provider_type="gis",
        base_url="https://gis.cupertino.org/cupgis/rest/services/Public/Parcels/MapServer",
    )
    provider = CupertinoGISProvider(metadata)

    # Mock the httpx GET request to avoid real network calls and fix the error
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        # Setup mock responses for different endpoints

        # 1. Response for validate_connection (base_url?f=json)
        mock_conn_resp = MagicMock(spec=httpx.Response)
        mock_conn_resp.status_code = 200
        mock_conn_resp.json.return_value = {}
        mock_conn_resp.raise_for_status.return_value = None

        # 2. Response for fetch_parcels (parcel_layer_url/query)
        mock_parcel_resp = MagicMock(spec=httpx.Response)
        mock_parcel_resp.status_code = 200
        mock_parcel_resp.json.return_value = {
            "features": [
                {
                    "attributes": {"APN": "123-456-789", "ADDRESS": "456 Oak Ave"},
                    "geometry": {"x": -122.0, "y": 37.0},
                },
                {
                    "attributes": {"APN": "999-999-999", "ADDRESS": "789 Pine St"},
                    "geometry": {"x": -122.1, "y": 37.1},
                },
            ]
        }
        mock_parcel_resp.raise_for_status.return_value = None

        async def side_effect(url, **kwargs):
            if "/0/query" in url:
                return mock_parcel_resp
            return mock_conn_resp

        mock_get.side_effect = side_effect

        # Test validate_connection
        is_valid = asyncio.run(provider.validate_connection())
        assert is_valid is True

        # Test get_status
        status = asyncio.run(provider.get_status())
        assert status["status"] == "online"
        assert status["provider"] == "CupertinoGIS"

        # Test fetch_parcels
        parcels = asyncio.run(provider.fetch_parcels("Cupertino"))
        assert len(parcels) == 2
        assert parcels[0]["apn"] == "123-456-789"
        assert parcels[1]["address"] == "789 Pine St"


@pytest.mark.asyncio
async def test_school_data_provider(tmp_path):
    from providers.schools import SchoolDataProvider

    registry.clear()
    metadata = ProviderMetadata(name="SchoolData", provider_type="schools")
    from shapely.geometry import box

    path = tmp_path / "schools.geojson"
    gpd.GeoDataFrame(
        {"school_name": ["School A", "School B"]},
        geometry=[box(0, 0, 1, 1), box(2, 2, 3, 3)],
        crs=4326,
    ).to_file(path)
    config = {"boundary_file_path": str(path)}
    school_provider = SchoolDataProvider(metadata, config)
    registry.register(school_provider)

    # Test connection validation
    assert await school_provider.validate_connection()

    # Test fetching school boundaries
    school_boundaries = await school_provider.fetch_school_boundaries()
    assert len(school_boundaries) > 0

    # Test assigning schools to parcels
    parcels_gdf = gpd.GeoDataFrame(
        {"parcel_id": [1, 2], "geometry": [Point(0.5, 0.5), Point(2.5, 2.5)]},
        crs="EPSG:4326",
    )
    result = await school_provider.assign_schools_to_parcels(parcels_gdf)
    assert "school_name" in result.columns
    assert result["school_name"].tolist() == ["School A", "School B"]
