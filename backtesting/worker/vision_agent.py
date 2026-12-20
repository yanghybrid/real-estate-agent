import logging
from typing import List, Tuple, Optional
from worker.image_validator import ImageValidator
from worker.ollama_client import OllamaClient
from worker.schemas import Observation, ImageQualityMetrics

logger = logging.getLogger(__name__)

class VisionAgent:
    """
    Orchestrates the image validation and AI analysis pipeline.
    """
    def __init__(
        self,
        validator: ImageValidator,
        ollama_client: OllamaClient,
        prompt_path: str = "prompts/maintenance.txt"
    ):
        self.validator = validator
        self.ollama_client = ollama_client
        self.prompt_path = prompt_path
        self._system_prompt = self._load_prompt()

    def _load_prompt(self) -> str:
        """Loads the system prompt from the specified file."""
        try:
            with open(self.prompt_path, "r", encoding="utf-8") as f:
                return f.read().strip()
        except FileNotFoundError:
            logger.error(f"Prompt file not found at {self.prompt_path}")
            raise
        except Exception as e:
            logger.error(f"Failed to load prompt: {str(e)}")
            raise

    async def process_image(self, image_bytes: bytes) -> Tuple[Optional[List[Observation]], ImageQualityMetrics]:
        """
        The core pipeline: 
        1. Validate image quality.
        2. If valid, perform AI inference.
        3. Return observations and the quality metrics used.
        """
        # 1. Image Quality Validation
        quality_metrics = self.validator.validate(image_bytes)
        
        if not quality_metrics.valid:
            logger.warning(f"Image validation failed: {quality_metrics.error_message}")
            return None, quality_metrics

        # 2. AI Inference
        try:
            observations = await self.ollama_client.analyze_image(
                image_bytes=image_bytes,
                prompt=self._system_prompt
            )
            return observations, quality_metrics
        except Exception as e:
            logger.error(f"AI analysis failed: {str(e)}")
            # We return the metrics but no observations because inference failed
            raise

    def get_prompt_version(self) -> str:
        """Returns a simple identifier for the prompt (could be a hash in production)."""
        return "1.0"
