"""Shared Cupertino imagery configuration and ranking queries."""
import os
from pathlib import Path

from core.ollama.client import OllamaClient
from core.scoring_engine import ScoringEngine
from core.sync_engine import SyncEngine
from providers.base import ProviderMetadata
from providers.imagery_arcgis import ArcGISImageryProvider
from providers.registry import registry

MODEL = os.getenv("REA_MODEL", "gemma3:4b")
SERVICES = {
    2024: "2024Aerial",
    2023: "2023Aerial_ImageService",
    2022: "2022Aerial_ImageService",
    2019: "2019Aerial_ImageService",
}


def create_engine(db):
    for year, service in SERVICES.items():
        name = f"Cupertino Aerial {year}"
        if not registry.get(name):
            registry.register(ArcGISImageryProvider(ProviderMetadata(
                name=name, provider_type="imagery",
                base_url=f"https://gis.cupertino.org/cupgis/rest/services/Public/{service}/ImageServer",
            ), year=year))
    return SyncEngine(db, OllamaClient("http://localhost:11434", MODEL, timeout=180),
                      ScoringEngine(None))


def rankings(db, year, model=MODEL):
    return [dict(row) for row in db.execute_query("""
        WITH ranked AS (
          SELECT p.id AS property_id, p.apn, p.address, i.year, i.image_path,
                 a.id AS analysis_id, a.overall_score AS score, a.confidence, a.model_name,
                 ROW_NUMBER() OVER (PARTITION BY p.id ORDER BY a.id DESC) AS n
          FROM properties p JOIN property_imagery i ON i.property_id=p.id
          JOIN ai_analysis_results a ON a.imagery_id=i.id
          WHERE i.year=? AND a.model_name=?
        )
        SELECT property_id, apn, address, year, image_path, analysis_id,
               score, confidence, model_name
        FROM ranked WHERE n=1 ORDER BY score DESC, property_id
    """, (year, model))]


def pending(db, year, limit, model=MODEL):
    done = {r["property_id"] for r in rankings(db, year, model) if Path(r["image_path"]).is_file()}
    rows = db.execute_query("""SELECT DISTINCT property_id FROM parcels
                               WHERE geometry IS NOT NULL AND geometry != '' ORDER BY property_id""")
    return [r["property_id"] for r in rows if r["property_id"] not in done][:limit]
