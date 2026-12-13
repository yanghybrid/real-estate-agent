import pytest
import os
from core.database.manager import DatabaseManager

def test_database_initialization(temp_db_path):
    """Tests that the database initializes and creates tables."""
    db = DatabaseManager(temp_db_path)
    # Check if file exists
    assert os.path.exists(temp_db_path)
    
    # Test inserting a property
    db.execute_query(
        "INSERT INTO properties (apn, jurisdiction, address) VALUES (?, ?, ?)",
        ("123-456-789", "Cupertino", "123 Main St")
    )
    
    results = db.execute_query("SELECT address FROM properties WHERE apn = ?", ("123-456-789",))
    assert len(results) == 1
    assert results[0][0] == "123 Main St"

def test_unique_constraint(temp_db_path):
    """Tests the unique constraint on APN and Jurisdiction."""
    db = DatabaseManager(temp_db_path)
    db.execute_query(
        "INSERT INTO properties (apn, jurisdiction, address) VALUES (?, ?, ?)",
        ("123-456-789", "Cupertino", "First Address")
    )
    
    with pytest.raises(Exception):
        # Attempting to insert the same APN/Jurisdiction should fail
        db.execute_query(
            "INSERT INTO properties (apn, jurisdiction, address) VALUES (?, ?, ?)",
            ("123-456-789", "Cupertino", "Second Address")
        )
