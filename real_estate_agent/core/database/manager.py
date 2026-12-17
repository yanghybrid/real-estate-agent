import sqlite3
from pathlib import Path
from typing import Any, List, Dict

class DatabaseManager:
    def __init__(self, db_path: str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _initialize_db(self):
        # Create tables if they do not exist.  The schema is intentionally minimal for the test suite.
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.executescript(
                """
                CREATE TABLE IF NOT EXISTS properties (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    apn TEXT UNIQUE,
                    address TEXT,
                    geometry_wkt TEXT
                );

                CREATE TABLE IF NOT EXISTS schools (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT,
                    type TEXT,
                    boundary_wkt TEXT
                );

                CREATE TABLE IF NOT EXISTS imagery (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    property_id INTEGER,
                    year INTEGER,
                    path TEXT,
                    FOREIGN KEY(property_id) REFERENCES properties(id)
                );

                CREATE TABLE IF NOT EXISTS ai_analysis_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    imagery_id INTEGER,
                    overall_score REAL,
                    overall_summary TEXT,
                    FOREIGN KEY(imagery_id) REFERENCES imagery(id)
                );

                CREATE TABLE IF NOT EXISTS condition_observations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    analysis_id INTEGER,
                    category TEXT,
                    condition TEXT,
                    evidence TEXT,
                    confidence REAL,
                    requires_manual_review BOOLEAN,
                    FOREIGN KEY(analysis_id) REFERENCES ai_analysis_results(id)
                );
                """
            )
            conn.commit()

    def execute_query(self, query: str, params: tuple = ()) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def execute_non_query(self, query: str, params: tuple = ()):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            conn.commit()
