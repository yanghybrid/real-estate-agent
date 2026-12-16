from typing import Dict

class VisionPrompts:
    """
    Centralized repository for vision-related prompts used by the 
    Vision Inspector Agent.
    """

    MAINTENANCE_INSPECTION = {
        "system": (
            "You are an expert real estate inspector specializing in exterior property maintenance. "
            "Your task is to analyze aerial imagery and identify visible signs of neglect or damage. "
            "Provide your findings strictly in the requested JSON format."
        ),
        "user_template": (
            "Analyze this image of a residential property. Focus on the following areas: "
            "roof, driveway, front yard, backyard, swimming pool, and exterior structures. "
            "Identify any issues such as roof damage, overgrown vegetation, cracked pavement, "
            "debris, or deteriorating fences. \n\n"
            "Return a JSON object with an 'observations' list. Each observation must include: "
            "'category' (one of: excellent, good, fair, poor, severe, unknown, not_applicable), "
            "'evidence_description', 'visibility_status', 'confidence' (0.0 to 1.0), "
            "'image_identifier', and 'capture_date' (ISO format). "
            "Also include an 'overall_maintenance_score' from 0 to 100, where higher means more issues."
        )
    }

    HISTORICAL_COMPARISON = {
        "system": (
            "You are a real estate analyst comparing two images of the same property taken at different times. "
            "Your goal is to identify changes in maintenance condition or structural modifications."
        ),
        "user_template": (
            "Compare these two images of the same property. Identify observable changes such as: "
            "increasing vegetation overgrowth, roof deterioration, new construction, or landscaping changes. "
            "Classify the trend as 'improving', 'stable', 'declining', or 'mixed'."
        )
    }

    def get_prompt(self, prompt_type: str, template_key: str = "user_template") -> Dict[str, str]:
        """Retrieves a specific prompt component."""
        prompts = getattr(self, prompt_type.upper(), None)
        if not prompts:
            raise ValueError(f"Prompt type '{prompt_type}' not found.")
        return {k: v for k, v in prompts.items()}
