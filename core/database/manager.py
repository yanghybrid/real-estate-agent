from contextlib import closing
import sqlite3
from pathlib import Path
from typing import Optional, List, Any, Dict, Union
from core.logger import logger

class DatabaseManager:
    def __init__(self, db_path: str):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_db()

    def _get_connection(self):
        return sqlite3.connect(str(self.db_path))

    def _initialize_db(self):
        """Initializes the database and creates all tables required by Section 16."""
        logger.info(f"Initializing database at {self.db_path}")
        with closing(self._get_connection()) as conn, conn:
            cursor = conn.cursor()
            
            # --- Properties & Parcels ---
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS properties (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    apn TEXT NOT NULL,
                    jurisdiction TEXT NOT NULL,
                    address TEXT,
                    latitude REAL,
                    longitude REAL,
                    property_type TEXT,
                    land_use TEXT,
                    construction_year INTEGER,
                    UNIQUE(apn, jurisdiction)
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS parcels (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    property_id INTEGER,
                    geometry TEXT, -- WKT or GeoJSON
                    area REAL,
                    FOREIGN KEY(property_id) REFERENCES properties(id)
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS buildings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    parcel_id INTEGER,
                    building_area REAL,
                    footprint TEXT,
                    FOREIGN KEY(parcel_id) REFERENCES parcels(id)
                )
            """)

            # --- Schools & Boundaries ---
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS school_districts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE,
                    type TEXT
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS schools (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    district_id INTEGER,
                    name TEXT NOT NULL,
                    school_type TEXT,
                    grade_range TEXT,
                    address TEXT,
                    latitude REAL,
                    longitude REAL,
                    rating REAL,
                    rating_source TEXT,
                    FOREIGN KEY(district_id) REFERENCES school_districts(id)
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS school_attendance_boundaries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    school_id INTEGER,
                    geometry TEXT, -- WKT/GeoJSON
                    effective_date TEXT,
                    FOREIGN KEY(school_id) REFERENCES schools(id)
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS property_school_assignments (
                    property_id INTEGER,
                    school_id INTEGER,
                    PRIMARY KEY(property_id, school_id),
                    FOREIGN KEY(property_id) REFERENCES properties(id),
                    FOREIGN KEY(school_id) REFERENCES schools(id)
                )
            """)

            # --- Streets & Geography ---
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS streets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    city TEXT,
                    zip_code TEXT,
                    geometry TEXT
                )
            """)

            # --- Imagery ---
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS imagery_providers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE,
                    type TEXT,
                    base_url TEXT,
                    permissions TEXT
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS property_imagery (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    property_id INTEGER,
                    provider_id INTEGER,
                    year INTEGER,
                    capture_date TEXT,
                    image_path TEXT NOT NULL,
                    checksum TEXT,
                    metadata TEXT, -- JSON string
                    FOREIGN KEY(property_id) REFERENCES properties(id),
                    FOREIGN KEY(provider_id) REFERENCES imagery_providers(id)
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS imagery_coverage (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    provider_id INTEGER,
                    city TEXT,
                    street TEXT,
                    coverage_percentage REAL,
                    last_updated TEXT,
                    FOREIGN KEY(provider_id) REFERENCES imagery_providers(id)
                )
            """)

            # --- AI Analysis & Observations ---
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS ai_analysis_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    imagery_id INTEGER,
                    overall_score REAL,
                    confidence REAL,
                    analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    model_name TEXT,
                    FOREIGN KEY(imagery_id) REFERENCES property_imagery(id)
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS condition_observations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    analysis_id INTEGER,
                    category TEXT, -- e.g., 'Roof', 'Driveway'
                    condition TEXT, -- Excellent, Good, Fair, Poor, Severe
                    evidence_description TEXT,
                    visibility_status TEXT,
                    confidence REAL,
                    FOREIGN KEY(analysis_id) REFERENCES ai_analysis_results(id)
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS historical_comparisons (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    property_id INTEGER,
                    previous_imagery_id INTEGER,
                    current_imagery_id INTEGER,
                    trend TEXT, -- Improving, Stable, Declining
                    change_description TEXT,
                    FOREIGN KEY(property_id) REFERENCES properties(id),
                    FOREIGN KEY(previous_imagery_id) REFERENCES property_imagery(id),
                    FOREIGN KEY(current_imagery_id) REFERENCES property_imagery(id)
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS property_scores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    property_id INTEGER,
                    maintenance_score REAL,
                    deterioration_score REAL,
                    school_match_score REAL,
                    overall_priority_score REAL,
                    calculated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(property_id) REFERENCES properties(id)
                )
            """)

            # --- Jobs & Logs ---
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS scan_jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    status TEXT, -- Pending, Running, Completed, Failed, Paused
                    mode TEXT,
                    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    finished_at TIMESTAMP
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS scan_job_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id INTEGER,
                    property_id INTEGER,
                    status TEXT,
                    error_message TEXT,
                    FOREIGN KEY(job_id) REFERENCES scan_jobs(id),
                    FOREIGN KEY(property_id) REFERENCES properties(id)
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS request_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    provider_id INTEGER,
                    request_type TEXT,
                    status_code INTEGER,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(provider_id) REFERENCES imagery_providers(id)
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS model_inference_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    model_name TEXT,
                    prompt_tokens INTEGER,
                    completion_tokens INTEGER,
                    duration_seconds REAL,
                    status TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # --- User & System ---
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS manual_reviews (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    analysis_id INTEGER,
                    reviewer_notes TEXT,
                    is_correct BOOLEAN,
                    corrected_condition TEXT,
                    reviewed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(analysis_id) REFERENCES ai_analysis_results(id)
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS user_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS data_source_permissions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    provider_name TEXT UNIQUE,
                    is_authorized BOOLEAN DEFAULT 0,
                    last_verified TIMESTAMP,
                    notes TEXT
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS application_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT,
                    message TEXT,
                    severity TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            conn.commit()
        logger.info("Database initialization complete.")

    def execute_query(self, query: str, params: tuple = ()) -> List[Any]:
        """Executes a query and returns results as a list of sqlite3.Row objects."""
        with closing(self._get_connection()) as conn, conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute(query, params)
            if query.strip().upper().startswith("SELECT"):
                return cursor.fetchall()
            conn.commit()
            return []

    def execute_non_query(self, query: str, params: tuple = ()):
        """Executes a command (INSERT, UPDATE, DELETE)."""
        with closing(self._get_connection()) as conn, conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            conn.commit()
            return cursor.lastrowid

    def get_imagery_id_by_path(self, image_path: str) -> Optional[int]:
        """Retrieves the imagery ID associated with a specific file path."""
        query = "SELECT id FROM property_imagery WHERE image_path = ?"
        results = self.execute_query(query, (image_path,))
        return results[0]['id'] if results else None

    def save_analysis_result(self, imagery_id: int, overall_score: float, confidence: float, model_name: str) -> int:
        """Persists an AI analysis result to the database."""
        query = """
            INSERT INTO ai_analysis_results (imagery_id, overall_score, confidence, model_name)
            VALUES (?, ?, ?, ?)
        """
        return self.execute_non_query(query, (imagery_id, overall_score, confidence, model_name))

    def save_observation(self, analysis_id: int, category: str, condition: str, evidence: str, visibility: str, confidence: float) -> int:
        """Persists an individual observation from an analysis."""
        query = """
            INSERT INTO condition_observations (analysis_id, category, condition, evidence_description, visibility_status, confidence)
            VALUES (?, ?, ?, ?, ?, ?)
        """
        return self.execute_non_query(query, (analysis_id, category, condition, evidence, visibility, confidence))

    def save_historical_comparison(self, property_id: int, prev_imagery_id: int, curr_imagery_id: int, trend: str, description: str) -> int:
        """Persists a historical comparison result."""
        query = """
            INSERT INTO historical_comparisons (property_id, previous_imagery_id, current_imagery_id, trend, change_description)
            VALUES (?, ?, ?, ?, ?)
        """
        return self.execute_non_query(query, (property_id, prev_imagery_id, curr_imagery_id, trend, description))
