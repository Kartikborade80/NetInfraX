import json
import sqlite3
from pathlib import Path


class OfflineBufferQueue:
    """Durable SQLite queue that stores collector events whenever the main backend is unreachable."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS buffered_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    method TEXT NOT NULL,
                    endpoint TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.commit()

    def enqueue(self, method: str, endpoint: str, payload: dict) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO buffered_events (method, endpoint, payload_json) VALUES (?, ?, ?)",
                (method.upper(), endpoint, json.dumps(payload)),
            )
            conn.commit()
            return int(cur.lastrowid)

    def pending_count(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM buffered_events").fetchone()
            return int(row["cnt"]) if row else 0

    def peek_batch(self, limit: int = 50) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, method, endpoint, payload_json FROM buffered_events ORDER BY id ASC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {
                "id": int(r["id"]),
                "method": r["method"],
                "endpoint": r["endpoint"],
                "payload": json.loads(r["payload_json"]),
            }
            for r in rows
        ]

    def mark_delivered(self, event_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM buffered_events WHERE id = ?", (event_id,))
            conn.commit()
