from enum import Enum
from typing import Dict, List

from pydantic import BaseModel


class MaintenanceCategory(str, Enum):
    ROOF = "roof"
    FRONT_YARD = "front_yard"
    BACKYARD = "backyard"
    DEBRIS = "debris"
    DRIVEWAY = "driveway"
    FENCE = "fence"
    POOL = "pool"


class ConditionLevel(str, Enum):
    EXCELLENT = "excellent"
    GOOD = "good"
    FAIR = "fair"
    POOR = "poor"
    SEVERE = "severe"
    UNKNOWN = "unknown"
    NOT_APPLICABLE = "not_applicable"


class ImageQualityMetrics(BaseModel):
    resolution: str
    color_depth: int
    compression_ratio: float
    is_corrupted: bool


class Observation(BaseModel):
    category: MaintenanceCategory
    condition: ConditionLevel
    confidence: float
    evidence_description: str
    visibility_status: str  # e.g., "visible", "occluded"


class AnalysisResult(BaseModel):
    image_id: str
    capture_date: str
    observations: List[Observation]
    quality_metrics: ImageQualityMetrics


class WorkerHeartbeat(BaseModel):
    worker_id: str
    status: str
    model_name: str
    current_task_id: str | None = None
    timestamp: str  # ISO8601


class KafkaMetadataHeaders(BaseModel):
    message_type: str
    source: str
    correlation_id: str
