from typing import Any

from agents.base import BaseAgent
from core.logger import logger
from core.ollama.client import OllamaClient
from real_estate_agent.worker.schemas import AnalysisResult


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
            "You are an expert residential property inspector. "
            "Analyze this aerial imagery and identify visible exterior maintenance issues. "
            "Focus on: Roof condition, vegetation overgrowth, driveway deterioration, "
            "swimming pool condition, debris, and general landscaping. Report each category at most once. Omit hidden features. "
            "\n\nReturn ONLY a JSON object with the following structure:\n"
            "{\n"
            '  "overall_summary": "string",\n'
            '  "observations": [\n'
            "    {\n"
            '      "category": "Roof | Vegetation | Driveway | Pool | Debris | Landscaping | Other",\n'
            '      "condition": "Excellent | Good | Fair | Poor | Severe",\n'
            '      "evidence": "string description of what is visible",\n'
            '      "confidence": float (0.0 to 1.0),\n'
            '      "requires_manual_review": boolean\n'
            "    }\n"
            "  ]\n"
            "}"
        )

    async def run(self, image_base64: str) -> dict[str, Any]:
        """
        Performs vision analysis on a base64 encoded image.
        """
        logger.info(f"[{self.name}] Starting vision analysis...")
        try:
            # We use generate_structured_json to ensure the output is parseable
            result = await self.client.generate_structured_json(
                self.analysis_prompt,
                image_base64,
                schema=AnalysisResult.model_json_schema(),
            )
            logger.info(f"[{self.name}] Analysis complete.")
            return result
        except Exception as e:
            logger.error(f"[{self.name}] Vision analysis failed: {e}")
            raise
