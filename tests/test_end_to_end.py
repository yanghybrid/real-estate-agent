import base64
import json
import os
from io import BytesIO
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from PIL import Image

from core.database.manager import DatabaseManager
from core.ollama.client import OllamaClient
from core.scoring_engine import ScoringEngine
from core.sync_engine import SyncEngine
from providers.base import ProviderMetadata
from providers.gis_cupertino import CupertinoGISProvider
from providers.imagery_arcgis import ArcGISImageryProvider
from providers.registry import registry
from providers.school_provider import SchoolProvider


@pytest.mark.asyncio
async def test_full_system_lifecycle(tmp_path, monkeypatch):
    """
    End-to-End Test:
    1. Sync Properties (GIS)
    2. Sync Schools (Boundaries)
    3. Sync Imagery (ArcGIS)
    4. Analyze Property (Ollama Vision)
    5. Verify Database Persistence & Scoring
    """
    # --- SETUP ---
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(registry, "_providers", {})
    db_manager = DatabaseManager(str(tmp_path / "test.db"))
    ollama_client = OllamaClient(
        base_url="http://localhost:11434", model_name="gemma4:26b"
    )
    scoring_engine = ScoringEngine(None)  # Using default config for test
    sync_engine = SyncEngine(
        db_manager, ollama_client=ollama_client, scoring_engine=scoring_engine
    )

    # Register all providers
    registry.register(
        CupertinoGISProvider(
            ProviderMetadata(
                name="CupertinoGIS",
                provider_type="gis",
                base_url="https://gis.cupertino.org/cupgis/rest/services/Public/Parcels/MapServer",
            )
        )
    )
    registry.register(
        SchoolProvider(ProviderMetadata(name="CupertinoSchool", provider_type="school"))
    )
    registry.register(
        ArcGISImageryProvider(
            ProviderMetadata(
                name="ArcGISImg",
                provider_type="imagery",
                base_url="https://gis.cupertino.org/cupgis/rest/services/Public/2024Aerial/ImageServer",
            )
        )
    )

    # --- STEP 1: SYNC PROPERTIES (MOCKING GIS) ---
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        # Mock ArcGIS response for properties
        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "features": [
                {
                    "attributes": {"APN": "TEST-APN-1", "ADDRESS": "123 Test St"},
                    "geometry": {"x": -122.0, "y": 37.0},
                }
            ]
        }
        mock_resp.raise_for_status.return_value = None
        mock_get.return_value = mock_resp

        prop_stats = await sync_engine.sync_properties("Cupertino", limit=1)
        assert prop_stats["created"] == 1

    # Verify property in DB
    prop = db_manager.execute_query(
        "SELECT id, apn FROM properties WHERE apn = 'TEST-APN-1'"
    )
    assert len(prop) == 1
    target_property_id = prop[0]["id"]

    parcel = db_manager.execute_query(
        "SELECT geometry FROM parcels WHERE property_id = ?", (target_property_id,)
    )
    assert parcel[0]["geometry"] == "POINT (-122 37)"

    source = tmp_path / "schools.json"
    source.write_text(
        json.dumps(
            {
                "Cupertino": [
                    {
                        "district": {"name": "Test District", "type": "Elementary"},
                        "school": {
                            "name": "Test School",
                            "type": "Elementary",
                            "grade_range": "K-5",
                            "address": "Test",
                            "latitude": 37,
                            "longitude": -122,
                            "rating": None,
                            "rating_source": None,
                        },
                        "boundary_wkt": "POLYGON ((-123 36,-121 36,-121 38,-123 38,-123 36))",
                    }
                ]
            }
        )
    )
    monkeypatch.setenv("REA_SCHOOLS_FILE", str(source))
    school_stats = await sync_engine.sync_schools("Cupertino", limit=1)
    assert school_stats["schools"] == 1

    # --- STEP 3: SYNC IMAGERY (MOCKING IMAGERY SERVER) ---
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_resp = MagicMock(spec=httpx.Response)
        mock_resp.status_code = 200
        jpeg = BytesIO()
        Image.new("RGB", (600, 600), color=(90, 130, 100)).save(jpeg, format="JPEG")
        mock_resp.content = jpeg.getvalue()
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
            "response": json.dumps(
                {
                    "overall_summary": "Visible roof damage and overgrown weeds.",
                    "observations": [
                        {
                            "category": "Roof",
                            "condition": "Poor",
                            "evidence": "Missing shingles visible on north side.",
                            "confidence": 0.9,
                            "requires_manual_review": False,
                        },
                        {
                            "category": "Vegetation",
                            "condition": "Severe",
                            "evidence": "Large bushes obscuring front window.",
                            "confidence": 0.85,
                            "requires_manual_review": True,
                        },
                    ],
                }
            )
        }
        mock_resp.raise_for_status.return_value = None
        mock_post.return_value = mock_resp

        analysis_res = await sync_engine.analyze_property(imagery_id)
        assert mock_post.call_args.kwargs["json"]["images"] == [
            base64.b64encode(jpeg.getvalue()).decode()
        ]
        assert (
            analysis_res["score"] > 0
        )  # Should have a non-zero score due to Poor/Severe conditions

    # --- STEP 5: FINAL DATABASE VERIFICATION ---
    # Verify Analysis Result exists
    analysis_check = db_manager.execute_query(
        "SELECT id, overall_score FROM ai_analysis_results WHERE imagery_id = ?",
        (imagery_id,),
    )
    assert len(analysis_check) == 1
    assert analysis_check[0]["overall_score"] > 0

    # Verify Observations exist
    obs_check = db_manager.execute_query(
        "SELECT category, condition FROM condition_observations WHERE analysis_id = ? ORDER BY id",
        (analysis_check[0]["id"],),
    )
    assert len(obs_check) == 2
    assert obs_check[0]["category"] == "Roof"
    assert obs_check[1]["condition"] == "Severe"

    print("\n✅ End-to-End Integration Test Passed Successfully!")
