import sqlite3
from pathlib import Path
from typing import Optional
from core.logger import logger

class DatabaseManager:
    def __init__(self, db_path: str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_db()

    def _get_connection(self):
        return sqlite3.connect(str(self.db_path))

    def _initialize_db(self):
        """Initializes the database and creates tables."""
        logger.info(f"Initializing database at {self.db_path}")
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Properties table (APN + Jurisdiction as identifier)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS properties (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    apn TEXT NOT NULL,
                    jurisdiction TEXT NOT NULL,
                    address TEXT,
                    latitude REAL,
                    longitude REAL,
                    UNIQUE(apn, jurisdiction)
                )
            """)

            # Schools table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS schools (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    attendance_area_id TEXT,
                    district TEXT
                )
            """)

            # Imagery table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS imagery (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    property_id INTEGER,
                    year INTEGER,
                    image_url TEXT,
                    FOREIGN KEY(property_id) REFERENCES properties(id)
                )
            """)

            # Analysis Results table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS analysis_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    imagery_id INTEGER,
                    issues TEXT, -- JSON string
                    confidence REAL,
                    analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(imagery_id) REFERENCES imagery(id)
                )
            """)

            # Scan Jobs table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS scan_jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    status TEXT,
                    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    finished_at TIMESTAMP
                )
            """)

            # Data Sources table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS data_sources (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT,
                    type TEXT,
                    url TEXT,
                    permissions TEXT
                )
            """)
            
            conn.commit()
        logger.info("Database initialization complete.")

    def execute_query(self, query: str, params: tuple = ()):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            conn.commit()
            return cursor.fetchall()
