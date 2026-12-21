"""Shared Cupertino imagery configuration and ranking queries."""

import os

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
            registry.register(
                ArcGISImageryProvider(
                    ProviderMetadata(
                        name=name,
                        provider_type="imagery",
                        base_url=f"https://gis.cupertino.org/cupgis/rest/services/Public/{service}/ImageServer",
                    ),
                    year=year,
                )
            )
    alternate = "Cupertino 2024 COG"
    if not registry.get(alternate):
        registry.register(
            ArcGISImageryProvider(
                ProviderMetadata(
                    name=alternate,
                    provider_type="imagery",
                    base_url="https://gis.cupertino.org/cupgis/rest/services/Public/Aerial_2024_cog2_WGS84/ImageServer",
                ),
                year=2024,
            )
        )
    return SyncEngine(
        db,
        OllamaClient("http://localhost:11434", MODEL, timeout=180),
        ScoringEngine(None),
    )
