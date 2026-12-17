from enum import Enum
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

class ConditionCategory(str, Enum):
    EXCELLENT = "excellent"
    GOOD = "good"
    FAIR = "fair"
    POOR = "poor"
    SEVERE = "severe"
    UNKNOWN = "unknown"
    NOT_APPLICABLE = "not_applicable"

class Observation(BaseModel):
    category: ConditionCategory
    evidence_description: str = Field(..., description="Detailed description of what was observed.")
    visibility_status: str = Field(..., description="How clearly the item was visible (e.g., 'clear', 'partially obscured', 'not visible').")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score from 0 to 1.")
    image_identifier: str = Field(..., description="Identifier for the image where this was observed.")
    capture_date: datetime = Field(..., description="The date the imagery was captured.")
    manual_review_required: bool = Field(default=False, description="Whether a human should verify this observation.")

class PropertyAnalysisResult(BaseModel):
    property_id: str
    observations: List[Observation]
    overall_maintenance_score: float = Field(..., ge=0.0, le=100.0)
    analysis_timestamp: datetime = Field(default_factory=datetime.now)
