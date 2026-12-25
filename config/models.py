from pydantic import BaseModel, Field, HttpUrl
from typing import List, Optional, Dict, Any

class OllamaConfig(BaseModel):
    base_url: str = "http://localhost:11434"
    preferred_model: str = "gemma4:26b"
    fallback_model: str = "gemma3:12b"
    temperature: float = 0.1
    timeout_seconds: int = 180
    concurrency: int = 1

class GeographicConfig(BaseModel):
    country: str = "United States"
    state: str = "California"
    county: str = "Santa Clara"
    city: str = "Cupertino"
    property_types: List[str] = Field(default_factory=lambda: ["single_family"])

class ImageryConfig(BaseModel):
    preferred_years: List[int] = Field(default_factory=lambda: [2026, 2025, 2024])
    image_size: int = 768
    parcel_buffer_meters: float = 3.0
    prefer_local_imagery: bool = True
    require_verified_permissions: bool = True

class ScanningConfig(BaseModel):
    enabled: bool = False
    mode: str = "property"  # e.g., 'property', 'street'
    streets_per_day: int = 10
    properties_per_day: int = 100
    start_time: str = "01:00"
    resume_interrupted_jobs: bool = True

class RequestsConfig(BaseModel):
    max_concurrency: int = 1
    minimum_interval_seconds: int = 5
    max_daily_requests: int = 300
    max_retries: int = 3
    respect_retry_after: bool = True
    stop_on_access_denied: bool = True

class ScoringConfig(BaseModel):
    minimum_confidence: float = 0.7
    minimum_evidence_coverage: float = 0.6
    candidate_threshold: int = 65
    priority_threshold: int = 80

class StorageConfig(BaseModel):
    database: str = "data/database/real_estate.db"
    imagery_directory: str = "data/imagery"
    cache_directory: str = "data/cache"
    reports_directory: str = "data/reports"
    max_storage_gb: int = 100

class DashboardConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8501

class DataSourcesConfig(BaseModel):
    permissions_notes: str = ""

class AppConfig(BaseModel):
    application: Dict[str, Any] = {
        "name": "real-estate-agent",
        "environment": "local",
        "timezone": "America/Los_Angeles"
    }
    target: GeographicConfig = Field(default_factory=GeographicConfig)
    ollama: OllamaConfig = Field(default_factory=OllamaConfig)
    imagery: ImageryConfig = Field(default_factory=ImageryConfig)
    scanning: ScanningConfig = Field(default_factory=ScanningConfig)
    requests: RequestsConfig = Field(default_factory=RequestsConfig)
    scoring: ScoringConfig = Field(default_factory=ScoringConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    dashboard: DashboardConfig = Field(default_factory=DashboardConfig)
    data_sources: DataSourcesConfig = Field(default_factory=DataSourcesConfig)
