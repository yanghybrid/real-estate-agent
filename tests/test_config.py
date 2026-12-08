import pytest
from config.models import AppConfig, OllamaConfig, GeographicConfig

def test_config_validation():
    """Tests that Pydantic models validate correctly."""
    valid_data = {
        "ollama": {"base_url": "http://localhost:11434", "model_name": "gemma2"},
        "geography": {"target_city": "Cupertino", "state": "CA"},
        "processing": {"imagery_years": [2022]},
        "data_sources": {"permissions_notes": "test"},
        "storage_path": "./test_data"
    }
    config = AppConfig(**valid_data)
    assert config.ollama.model_name == "gemma2"
    assert config.geography.target_city == "Cupertino"

def test_config_invalid_data():
    """Tests that invalid data raises validation errors."""
    invalid_data = {
        "ollama": {"base_url": 123},  # Should be string
        "geography": {"target_city": "Cupertino"},
        "processing": {},
        "data_sources": {},
        "storage_path": "./test"
    }
    with pytest.raises(Exception):
        AppConfig(**invalid_data)
