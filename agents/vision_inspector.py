import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from core.ollama.client import OllamaClient
from core.image.utils import encode_image_to_base64
from core.database.manager import DatabaseManager
from providers.imagery_provider import ImageryProvider
from prompts.vision_prompts import VisionPrompts
from models.analysis import PropertyAnalysisResult, Observation, ConditionCategory

logger = logging.getLogger("real_estate_agent")

class VisionInspectorAgent:
    """
    The core analytical agent responsible for inspecting property images 
    using local vision LLMs.
    """

    def __init__(
        self, 
        ollama_client: OllamaClient, 
        imagery_provider: ImageryProvider,
        prompts: VisionPrompts,
        db_manager: DatabaseManager
    ):
        self.ollama_client = ollama_client
        self.imagery_provider = imagery_provider
        self.prompts = prompts
        self.db_manager = db_manager

    async def analyze_property(
        self, 
        property_id: str, 
        bbox: tuple, 
        layer_id: str, 
        capture_date: datetime
    ) -> Optional[PropertyAnalysisResult]:
        """
        Performs a full analysis of a property's condition based on imagery.
        """
        logger.info(f"Starting vision analysis for property: {property_id}")

        # 1. Retrieve Imagery
        image_path = await self.imagery_provider.fetch_imagery(bbox, layer_id)
        if not image_path or not image_path.exists():
            logger.error(f"Could not retrieve imagery for property {property_id}")
            return None

        # 2. Prepare Prompt and Image
        prompt_data = self.prompts.get_prompt("MAINTENANCE_INSPECTION")
        system_prompt = prompt_data["system"]
        user_prompt = prompt_data["user_template"]
        
        try:
            image_base64 = encode_image_to_base64(image_path)
        except Exception as e:
            logger.error(f"Failed to encode image for property {property_id}: {e}")
            return None

        # 3. Perform Vision Inference
        # We combine system and user prompts for the model
        full_prompt = f"{system_prompt}\n\n{user_prompt}"
        
        try:
            logger.info(f"Sending imagery to Ollama for property {property_id}")
            raw_json = await self.ollama_client.generate_structured_json(full_prompt)
            # Note: generate_structured_json already returns a dict from json.loads()
        except Exception as e:
            logger.error(f"Ollama vision inference failed for property {property_id}: {e}")
            return None

        # 4. Validate and Parse Results
        try:
            observations = []
            for obs_data in raw_json.get("observations", []):
                observations.append(Observation(
                    category=ConditionCategory(obs_data["category"]),
                    evidence_description=obs_data["evidence_description"],
                    visibility_status=obs_data["visibility_status"],
                    confidence=float(obs_data["confidence"]),
                    image_identifier=str(image_path),
                    capture_date=capture_date,
                    manual_review_required=obs_data.get("manual_review_required", False)
                ))

            result = PropertyAnalysisResult(
                property_id=property_id,
                observations=observations,
                overall_maintenance_score=float(raw_json.get("overall_maintenance_score", 0.0)),
                analysis_timestamp=datetime.now()
            )

            # Persist to Database
            imagery_id = self.db_manager.get_imagery_id_by_path(str(image_path))
            if imagery_id:
                analysis_id = self.db_manager.save_analysis_result(
                    imagery_id=imagery_id,
                    overall_score=result.overall_maintenance_score,
                    confidence=result.observations[0].confidence if result.observations else 0.0,
                    model_name="gemma4:26b"  # In a real app, this would be dynamic
                )
                for obs in result.observations:
                    self.db_manager.save_observation(
                        analysis_id=analysis_id,
                        category=obs.category.value,
                        condition=obs.category.value,  # Mapping category to condition for now as per schema
                        evidence=obs.evidence_description,
                        visibility=obs.visibility_status,
                        confidence=obs.confidence
                    )
            else:
                logger.warning(f"No imagery record found in database for path {image_path}. Skipping persistence.")
            
            logger.info(f"Successfully analyzed property {property_id}. Score: {result.overall_maintenance_score}")
            return result

        except Exception as e:
            logger.error(f"Failed to parse vision results for property {property_id}: {e}. Raw data: {raw_json}")
            return None
