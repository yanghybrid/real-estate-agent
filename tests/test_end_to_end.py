import asyncio
import pytest
import os
import shutil
from pathlib import Path
from unittest.mock import patch, AsyncMock, MagicMock
import httpx

from core.database.manager import DatabaseManager
from core.sync_engine import SyncEngine
from core.ollama.client import OllamaClient
from core.scoring_engine import ScoringEngine
from providers.registry import registry
from providers.gis_cupertino import CupertinoGISProvider
from providers.school_provider import SchoolProvider
from providers.imagery_arcgis import ArcGISImageryProvider
from providers.base import ProviderMetadata

# Test Constants
TEST_DB_PATH = "data/database/test_real_estate.db"
TEST_IMAGERY_DIR = "data/imagery"

@pytest.fixture(scope="module", autouse=True)
def cleanup_test_env():
    """Cleans up test database and imagery before and after tests."""
    # Setup: Ensure clean state
    for path in [TEST_DB_PATH, TEST_IMAGERY_DIR]:
        p = Path(path)
        if p.exists():
            if p.is_dir():
                shutil.rmtree(p)
            else:
                os.remove(p)
    
    yield

    # Teardown: Clean up after tests
    for path in [TEST_DB_PATH, TEST_IMAGERY_DIR]:
        p = Path(path)
        if p.exists():
            if p.is_dir():
                shutil.rmtree(p)
            else:
                os.remove(p)

@pytest.mark.asyncio
async def test_full_system_lifecycle():
    """
    End-to-End Test: 
    1. Sync Properties (GIS)
    2. Sync Schools (Boundaries)
    3. Sync Imagery (ArcGIS)
    4. Analyze Property (Ollama Vision)
    5. Verify Database Persistence & Scoring
    """
    # --- SETUP ---
    db_manager = DatabaseManager(TEST_DB_PATH)
    ollama_client = OllamaClient(base_url="http://localhost:11434", model_name="gemma4:26b")
    scoring_engine = ScoringEngine(None) # Using default config for test
    sync_engine = SyncEngine(db_manager, ollama_client=ollama_client, scoring_engine=scoring_engine)

    # Register all providers
    registry.clear()
    registry.register(CupertinoGISProvider(ProviderMetadata(name="CupertinoGIS", provider_type="gis", base_url="https://gis.cupertino.org/cupgis/rest/services/Public")))
    registry.register(SchoolProvider(ProviderMetadata(name="CupertinoSchool", provider_type="school")))
    registry.register(ArcGISImageryProvider(ProviderMetadata(name="ArcGISImg", provider_type="imagery", base_url="https://gis.cupertino.org/cupgis/rest/services/Public/2024Aerial/ImageServer")))

    # --- STEP 1: SYNC PROPERTIES (MOCKING GIS) ---
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        # Mock ArcGIS response for properties
        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "features": [{
                "attributes": {"APN": "TEST-APN-1", "ADDRESS": "123 Test St"},
                "geometry": {"x": -122.0, "y": 37.0}
            }]
        }
        mock_resp.raise_for_status.return_value = None
        mock_get.return_value = mock_resp

        prop_stats = await sync_engine.sync_properties("Cupertino", limit=1)
        assert prop_stats["created"] == 1
    
    # Verify property in DB
    prop = db_manager.execute_query("SELECT id, apn FROM properties WHERE apn = 'TEST-APN-1'")
    assert len(prop) == 1
    target_property_id = prop[0]["id"]

    # --- STEP 2: SYNC SCHOOLS (MOCKING SCHOOLS) ---
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 200
        mock_resp.json.return_value = [{
            "district": {"name": "Test District", "type": "Elementary"},
            "school": {
                "name": "Test School", "type": "Elementary", "grade_range": "K-5",
                "address": "1 Test Way", "latitude": 37.0, "longitude": -122.0,
                "rating": 9.0, "rating_source": "Mock"
            },
            "boundary_wkt": "POLYGON ((-122.1 36.9, -121.9 36.9, -121.9 37.1, -122.1 37.1, -122.1 36.9))"
        }]
        mock_resp.raise_for_status.return_value = None
        mock_get.return_value = mock_resp

        school_stats = await sync_engine.sync_schools("Cupertino", limit=1)
        assert school_stats["schools"] == 1

    # --- STEP 3: SYNC IMAGERY (MOCKING IMAGERY SERVER) ---
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 200
        # Return a valid small JPEG byte string
        mock_resp.content = b'\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00\x60\x00\x60\x00\x00'
        mock_resp.raise_for_status.return_value = None
        mock_get.return_value = mock_resp

        img_res = await sync_engine.sync_imagery(target_property_id, 2024)
        assert img_res["success"] is True
        imagery_id = img_res["imagery_id"]
        assert os.path.exists(img_res["path"])

    # --- STEP 4: ANALYZE PROPERTY (MOCKING OLLAMA VISION) ---
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 200
        # Mock the structured JSON response from Vision LLM
        mock_resp.json.return_value = {
            "overall_summary": "Visible roof damage and overgrown weeds.",
            "observations": [
                {
                    "category": "Roof",
                    "condition": "Poor",
                    "evidence": "Missing shingles visible on north side.",
                    "confidence": 0.9,
                    "requires_manual_review": False
                },
                {
                    "category": "Vegetation",
                    "condition": "Severe",
                    "evidence": "Large bushes obscuring front window.",
                    "confidence": 0.85,
                    "requires_manual_review": True
                }
            ]
        }
        mock_resp.raise_for_status.return_value = None
        mock_post.return_value = mock_resp

        analysis_res = await sync_engine.analyze_property(imagery_id)
        assert analysis_res["score"] > 0  # Should have a non-zero score due to Poor/Severe conditions

    # --- STEP 5: FINAL DATABASE VERIFICATION ---
    # Verify Analysis Result exists
    analysis_check = db_manager.execute_query("SELECT overall_score FROM ai_analysis_results WHERE imagery_id = ?", (imagery_id,))
    assert len(analysis_check) == 1
    assert analysis_check[0]["overall_score"] > 0

    # Verify Observations exist
    obs_check = db_manager.execute_query("SELECT category, condition FROM condition_observations WHERE analysis_id = ?", (analysis_check[0]["id"],))
    assert len(obs_check) == 2
    assert obs_check[0]["category"] == "Roof"
    assert obs_check[1]["condition"] == "Severe"

    print("\n✅ End-to-End Integration Test Passed Successfully!")
