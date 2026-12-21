from core.logger import logger

class ScoringEngine:
    """
    Minimal scoring engine that returns a deterministic score.
    """

    def __init__(self, config=None):
        self.config = config or {}

    def compute_score(self, observations: list) -> float:
        """
        Compute a simple maintenance score based on the number of observations.
        """
        logger.debug(f"Computing score for {len(observations)} observations")
        return min(100.0, len(observations) * 10)
