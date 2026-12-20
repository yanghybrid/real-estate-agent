import sqlite3
from pathlib import Path
from typing import Optional


class DeduplicationStore:
    """
    Persistent deduplication store backed by SQLite.

    Stores a unique identifier for each processed message.  The table is
    created automatically if it does not exist.
    """

    def __init__(self, db_path: str | Path = "data/dedup.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._ensure_table()

    def _ensure_table(self) -> None:
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS seen_messages (
                message_id TEXT PRIMARY KEY,
                processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        self._conn.commit()

    def exists(self, message_id: str) -> bool:
        """
        Check if a message ID has already been processed.

        Parameters
        ----------
        message_id : str

        Returns
        -------
        bool
        """
        cur = self._conn.execute(
            "SELECT 1 FROM seen_messages WHERE message_id = ?", (message_id,)
        )
        return cur.fetchone() is not None

    def add(self, message_id: str) -> None:
        """
        Record a new processed message ID.

        Parameters
        ----------
        message_id : str
        """
        if self.exists(message_id):
            return
        self._conn.execute(
            "INSERT INTO seen_messages (message_id) VALUES (?)", (message_id,)
        )
        self._conn.commit()

    def close(self) -> None:
        """Close the SQLite connection."""
        self._conn.close()
