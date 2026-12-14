import pytest
from config.models import AppConfig

def test_config_validation():
    """Tests that Pydantic models validate correctly with the new schema."""
    valid_data = {
        "application": {
            "name": "test-agent",
            "environment": "test",
            "timezone": "UTC"
        },
        "target": {
            "city": "Cupertino",
            "state": "CA"
        },
        "ollama": {
            "base_url": "http://localhost:11434", 
            "preferred_model": "gemma2"
        },
        "imagery": {
            "preferred_years": [2022]
        },
        "scanning": {},  # Uses defaults
        "requests": {},  # Uses defaults
        "scoring": {},   # Uses defaults
        "storage": {
            "database": "./test_data/test.db"
        },
        "dashboard": {}, # Uses defaults
        "data_sources": {
            "permissions_notes": "test"
        }
    }
    config = AppConfig(**valid_data)
    assert config.ollama.preferred_model == "gemma2"
    assert config.target.city == "Cupertino"
    assert config.storage.database == "./test_data/test.db"

def test_config_invalid_data():
    """Tests that invalid data raises validation errors."""
    # Missing required top-level keys like 'target' or 'ollama'
    invalid_data = {
        "application": {"name": "test"},
        "ollama": {"base_url": 123},  # Should be string
    }
    with pytest.raises(Exception):
        AppConfig(**invalid_data)
