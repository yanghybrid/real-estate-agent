from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class KafkaMetadataHeaders(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["1", "1.0"]
    task_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,128}$")
    image_year: int = Field(ge=1800, le=2200)
    image_format: Literal["jpeg"]
    image_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    model_name: str = Field(min_length=1)
    prompt_version: Literal["1", "v1"]
    retry_count: int = Field(ge=0)
    created_at: AwareDatetime

    def wire(self):
        return {k: str(v) for k, v in self.model_dump(mode="json").items()}


class Observation(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, strict=True)
    category: Literal[
        "Roof", "Vegetation", "Driveway", "Pool", "Debris", "Landscaping", "Other"
    ]
    condition: Literal["Excellent", "Good", "Fair", "Poor", "Severe"]
    evidence: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)
    requires_manual_review: bool = True


class AnalysisResult(BaseModel):
    observations: list[Observation] = Field(min_length=1, max_length=7)
    overall_summary: str = ""


class ResultMessage(AnalysisResult):
    task_id: str
