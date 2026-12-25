import yaml
import os
from pathlib import Path
from dotenv import load_dotenv
from config.models import AppConfig

load_dotenv()

def load_config(config_path: str = "config/settings.yaml") -> AppConfig:
    """Loads configuration from a YAML file and validates it with Pydantic."""
    path = Path(config_path)
    
    if not path.exists():
        # Return default config if file doesn't exist
        return AppConfig()

    with open(path, 'r') as f:
        try:
            config_dict = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise ValueError(f"Error parsing YAML file at {config_path}: {e}")

    if config_dict is None:
        return AppConfig()

    # Override with environment variables if present, 
    # ensuring we respect the new model structure.
    if os.getenv("OLLAMA_BASE_URL"):
        if 'ollama' not in config_dict:
            config_dict['ollama'] = {}
        config_dict['ollama']['base_url'] = os.getenv("OLLAMA_BASE_URL")
    
    if os.getenv("OLLAMA_MODEL"):
        if 'ollama' not in config_dict:
            config_dict['ollama'] = {}
        config_dict['ollama']['preferred_model'] = os.getenv("OLLAMA_MODEL")

    try:
        return AppConfig(**config_dict)
    except Exception as e:
        raise ValueError(f"Configuration validation error for {config_path}: {e}")
