from pydantic import BaseModel, Field, HttpUrl
from typing import List, Optional

class OllamaConfig(BaseModel):
    base_url: str = "http://localhost:11434"
    model_name: str = "gemma2:9b"
    timeout: int = 60

class GeographicConfig(BaseModel):
    target_city: str = "Cupertino"
    state: str = "CA"
    school_attendance_areas: List[str] = Field(default_factory=list)
    boundaries_geojson_url: Optional[HttpUrl] = None

class ProcessingConfig(BaseModel):
    imagery_years: List[int] = Field(default_factory=lambda: [2023, 2024])
    daily_processing_limit: int = 100
    request_rate_limit_per_minute: int = 10

class DataSourcesConfig(BaseModel):
    gis_api_url: Optional[HttpUrl] = None
    imagery_provider_url: Optional[HttpUrl] = None
    permissions_notes: str = "Authorized use only"

class AppConfig(BaseModel):
    ollama: OllamaConfig
    geography: GeographicConfig
    processing: ProcessingConfig
    data_sources: DataSourcesConfig
    storage_path: str = "./data"
