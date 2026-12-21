import sqlite3
from pathlib import Path
from typing import Optional

class DeduplicationStore:
    """
    Persistent deduplication store backed by SQLite.
    Stores a unique identifier for each processed message.
    """

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_db()

    def _get_connection(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path))

    def _initialize_db(self) -> None:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS deduplication (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    message_id TEXT UNIQUE,
                    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.commit()

    def exists(self, message_id: str) -> bool:
        """Return True if the message ID is already stored."""
        query = "SELECT 1 FROM deduplication WHERE message_id = ?"
        with self._get_connection() as conn:
            cursor = conn.cursor()
            return cursor.execute(query, (message_id,)).fetchone() is not None

    def add(self, message_id: str) -> None:
        """Add a new message ID to the store."""
        query = "INSERT OR IGNORE INTO deduplication (message_id) VALUES (?)"
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (message_id,))
            conn.commit()

    def close(self) -> None:
        """Placeholder for compatibility; SQLite connections are closed per‑use."""
        pass
