from enum import Enum
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
from pydantic import BaseModel, Field, ConfigDict

class MaintenanceCategory(str, Enum):
    ROOF = "Roof"
    VEGETATION = "Vegetation"
    DRIVEWAY = "Driveway"
    POOL = "Pool"
    DEBRIS = "Debris"
    LANDSCAPING = "Landscaping"
    OTHER = "Other"

class ConditionLevel(str, Enum):
    EXCELLENT = "Excellent"
    GOOD = "Good"
    FAIR = "Fair"
    POOR = "Poor"
    SEVERE = "Severe"

class Observation(BaseModel):
    model_config = ConfigDict(frozen=True)
    
    category: MaintenanceCategory
    condition: ConditionLevel
    evidence: str
    confidence: float = Field(ge=0.0, le=1.0)
    requires_manual_review: bool

class ImageQualityMetrics(BaseModel):
    model_config = ConfigDict(frozen=True)
    
    valid: bool
    black_ratio: float
    cyan_ratio: float
    error_message: Optional[str] = None

class AnalysisResult(BaseModel):
    model_config = ConfigDict(frozen=True)
    
    schema_version: str = "1.0"
    task_id: str
    worker_id: str
    model: str
    status: str  # "success" or "error"
    image_sha256: str
    processing_time_ms: int
    image_quality: ImageQualityMetrics
    observations: List[Observation] = Field(default_factory=list)
    completed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class WorkerHeartbeat(BaseModel):
    model_config = ConfigDict(frozen=True)
    
    worker_id: str
    worker_status: str  # "idle", "processing", "error"
    current_task_id: Optional[str] = None
    model_name: str
    completed_tasks: int
    failed_tasks: int
    average_inference_time_ms: float
    images_per_hour: float
    memory_usage_bytes: int
    uptime_seconds: int
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class KafkaMetadataHeaders(BaseModel):
    """
    Validates the headers received from the input topic.
    Optional fields are provided with defaults to allow mock messages that omit them.
    """
    model_config = ConfigDict(frozen=True)
    
    schema_version: str
    task_id: str
    image_year: int
    image_format: str
    image_sha256: str
    model_name: str
    prompt_version: str
    retry_count: int
    created_at: datetime

    # Optional fields that may be absent in mock messages
    message_type: Optional[str] = None
    source: Optional[str] = None
    correlation_id: Optional[str] = None
