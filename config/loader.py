import yaml
import os
from pathlib import Path
from dotenv import load_dotenv
from .models import AppConfig

load_dotenv()

def load_config(config_path: str = "config/settings.yaml") -> AppConfig:
    """Loads configuration from a YAML file and validates it with Pydantic."""
    path = Path(config_path)
    
    if not path.exists():
        # Return default config if file doesn't exist for demonstration
        return AppConfig(
            ollama={"base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"), 
                    "model_name": os.getenv("OLLAMA_MODEL", "gemma2:9b")},
            geography={"target_city": "Cupertino", "state": "CA"},
            processing={"imagery_years": [2023, 2024]},
            data_sources={"permissions_notes": "Default settings"}
        )

    with open(path, 'r') as f:
        config_dict = yaml.safe_load(f)
    
    # Override with environment variables if present
    if os.getenv("OLLAMA_BASE_URL"):
        config_dict['ollama']['base_url'] = os.getenv("OLLAMA_BASE_URL")
    if os.getenv("OLLAMA_MODEL"):
        config_dict['ollama']['model_name'] = os.getenv("OLLAMA_MODEL")

    return AppConfig(**config_dict)
