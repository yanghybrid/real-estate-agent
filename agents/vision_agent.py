from typing import Any, Dict, Literal
from pydantic import BaseModel, Field, ConfigDict
from agents.base import BaseAgent
from core.ollama.client import OllamaClient
from core.logger import logger

class Observation(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    category: Literal["Roof", "Vegetation", "Driveway", "Pool", "Debris", "Landscaping", "Other"]
    condition: Literal["Excellent", "Good", "Fair", "Poor", "Severe"]
    evidence: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)
    requires_manual_review: bool = True


class Inspection(BaseModel):
    observations: list[Observation] = Field(max_length=7)


class VisionAgent(BaseAgent):
    """
    The Vision Inspector Agent.
    Uses local vision LLMs to inspect images for specific maintenance indicators.
    """

    def __init__(self, ollama_client: OllamaClient):
        super().__init__(name="VisionInspector")
        self.client = ollama_client
        # The prompt is designed to force the model into a strict JSON schema
        self.analysis_prompt = (
            "Inspect only the central parcel. Ignore neighboring properties and the gray mask. "
            "Never infer occupancy, people, ownership, or causes. Report only directly visible conditions. "
            "Shadows, roof color and trees alone are not damage. Omit hidden or absent features. "
            "Do not claim cracks, missing tiles, leaks or structural damage at this resolution. "
            "Only report large, unambiguous features. When uncertain omit the category. "
            "Use each category at most once. If no building is discernible return an empty observations array. "
            "Keep evidence concise and identify the location in the photo. "
            "Analyze this aerial imagery and identify visible exterior maintenance issues. "
            "Focus on: Roof condition, vegetation overgrowth, driveway deterioration, "
            "swimming pool condition, debris, and general landscaping. "
            "\n\nReturn ONLY a JSON object with the following structure:\n"
            "{\n"
            "  \"overall_summary\": \"string\",\n"
            "  \"observations\": [\n"
            "    {\n"
            "      \"category\": \"Roof | Vegetation | Driveway | Pool | Debris | Landscaping | Other\",\n"
            "      \"condition\": \"Excellent | Good | Fair | Poor | Severe\",\n"
            "      \"evidence\": \"string description of what is visible\",\n"
            "      \"confidence\": float (0.0 to 1.0),\n"
            "      \"requires_manual_review\": boolean\n"
            "    }\n"
            "  ]\n"
            "}"
        )

    async def run(self, image_base64: str) -> Dict[str, Any]:
        """
        Performs vision analysis on a base64 encoded image.
        """
        logger.info(f"[{self.name}] Starting vision analysis...")
        try:
            # We use generate_structured_json to ensure the output is parseable
            result = await self.client.generate_structured_json(self.analysis_prompt, image_base64, schema=Inspection.model_json_schema())
            logger.info(f"[{self.name}] Analysis complete.")
            inspection = Inspection.model_validate(result)
            unique = {}
            for item in inspection.observations:
                if item.category not in unique or item.confidence > unique[item.category].confidence:
                    unique[item.category] = item
            return {
                "observations": [item.model_dump() for item in unique.values()],
                "confidence": sum(o.confidence for o in unique.values()) / max(1, len(unique)),
            }
        except Exception as e:
            logger.error(f"[{self.name}] Vision analysis failed: {e}")
            raise
