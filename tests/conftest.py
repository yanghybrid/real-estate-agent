import pytest
import os
from pathlib import Path

@pytest.fixture
def temp_db_path(tmp_path):
    """Provides a temporary path for the SQLite database."""
    db_file = tmp_path / "test_real_estate.db"
    return str(db_file)
