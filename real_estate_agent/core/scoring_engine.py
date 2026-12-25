class ScoringEngine:
    def __init__(self, config=None):
        self.config = config or {}

    def calculate_maintenance_score(self, observations):
        # Simple deterministic scoring based on category weights.
        weights = {
            "Roof": 25,
            "Front yard": 20,
            "Backyard": 20,
            "Vegetation": 15,
            "Driveway": 10,
            "Fence": 10,
        }
        total_weight = sum(weights.values())
        score = 0
        for obs in observations:
            cat = obs.get("category")
            cond = obs.get("condition", "").lower()
            weight = weights.get(cat, 0)
            if cond in ("poor", "severe"):
                score += weight * 1.0
            elif cond == "fair":
                score += weight * 0.5
        return min(score, total_weight) / total_weight * 100
