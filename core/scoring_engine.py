from typing import Dict, Any, List
from core.logger import logger
from config.models import ScoringConfig

class ScoringEngine:
    """
    Implements deterministic property scoring based on configurable weights.
    Higher scores indicate higher maintenance priority (0-100).
    """

    def __init__(self, config: ScoringConfig):
        self.config = config
        # Default weights if not provided in a more complex config structure
        self.weights = {
            "Roof": 25,
            "Vegetation": 20,
            "Landscaping": 15,
            "Driveway": 10,
            "Pool": 10,
            "Debris": 10,
            "Other": 10
        }

    def calculate_maintenance_score(self, observations: List[Dict[str, Any]]) -> float:
        """
        Calculates a score based on the severity and category of observations.
        """
        if not observations:
            return 0.0

        total_weighted_severity = 0.0
        max_possible_weight = sum(self.weights.values())

        for obs in observations:
            category = obs.get("category", "Other")
            condition = obs.get("condition", "Good")
            confidence = obs.get("confidence", 1.0)
            
            weight = self.weights.get(category, 10)
            
            # Map condition to a severity multiplier (0.0 to 1.0)
            severity_map = {
                "Excellent": 0.0,
                "Good": 0.2,
                "Fair": 0.5,
                "Poor": 0.8,
                "Severe": 1.0
            }
            multiplier = severity_map.get(condition, 0.0)
            
            # Score is weighted by the importance of the category and the confidence of the AI
            total_weighted_severity += (weight * multiplier * confidence)

        # Normalize to a 0-100 scale
        score = (total_weighted_severity / max_possible_weight) * 100
        return round(min(100.0, score), 2)

    def calculate_overall_priority(self, maintenance_score: float, school_match: float = 0.0) -> float:
        """
        Combines maintenance issues with other factors like school match to get a final priority.
        """
        # This is a simple weighted combination for now
        return round((maintenance_score * 0.7) + (school_match * 0.3), 2)
