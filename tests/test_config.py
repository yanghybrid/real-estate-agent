import pytest
import yaml
import os
from pathlib import Path
from config.loader import load_config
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

def test_load_config_defaults(tmp_path):
    """Tests that loading a non-existent file returns default configuration."""
    config = load_config(str(tmp_path / "non_existent.yaml"))
    assert isinstance(config, AppConfig)
    assert config.target.city == "Cupertino"
    assert config.ollama.preferred_model == "gemma4:26b"

def test_load_config_valid_file(tmp_path):
    """Tests loading from a valid YAML file."""
    config_file = tmp_path / "settings.yaml"
    data = {
        "target": {"city": "San Jose"},
        "ollama": {"preferred_model": "gemma3:12b"}
    }
    config_file.write_text(yaml.dump(data))
    
    config = load_config(str(config_file))
    assert config.target.city == "San Jose"
    assert config.ollama.preferred_model == "gemma3:12b"

def test_load_config_invalid_yaml(tmp_path):
    """Tests that malformed YAML raises a ValueError."""
    config_file = tmp_path / "bad.yaml"
    config_file.write_text("key: [unclosed list")
    
    with pytest.raises(ValueError, match="Error parsing YAML file"):
        load_config(str(config_file))

def test_load_config_validation_error(tmp_path):
    """Tests that invalid data types raise a ValueError via Pydantic."""
    config_file = tmp_path / "invalid.yaml"
    data = {"target": {"city": 123}} # Should be string
    config_file.write_text(yaml.dump(data))
    
    with pytest.raises(ValueError, match="Configuration validation error"):
        load_config(str(config_file))

def test_env_override(tmp_path, monkeypatch):
    """Tests that environment variables override YAML settings."""
    config_file = tmp_path / "settings.yaml"
    data = {"ollama": {"preferred_model": "original-model"}}
    config_file.write_text(yaml.dump(data))
    
    monkeypatch.setenv("OLLAMA_MODEL", "env-model")
    
    config = load_config(str(config_file))
    assert config.ollama.preferred_model == "env-model"
