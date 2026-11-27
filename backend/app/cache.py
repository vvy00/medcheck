"""SQLite cache and check history (node 3 of the architecture).

Two tables:
    cache(key, value, expires_at)  JSON blobs from RxNorm / openFDA, with a TTL
    history(id, created_at, request, response)  every completed check

Uses only the standard library so SQLite can later be swapped for Postgres
behind the same four methods.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time


class Store:
    def __init__(self, path: str = ":memory:", ttl_seconds: int = 7 * 24 * 3600):
        self.ttl = ttl_seconds
        self._lock = threading.Lock()  # FastAPI runs sync endpoints in a thread pool
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.executescript(
            """
            CREATE TABLE IF NOT EXISTS cache (
                key TEXT PRIMARY KEY, value TEXT NOT NULL, expires_at REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT, created_at REAL NOT NULL,
                request TEXT NOT NULL, response TEXT NOT NULL);
            """
        )

    def cache_get(self, key: str):
        """Return the cached value, or ``None`` on a miss or expiry.

        A remembered "not found" is also stored as ``None``; use
        ``cache_lookup`` when you must tell that apart from a miss.
        """
        hit, value = self.cache_lookup(key)
        return value if hit else None

    def cache_lookup(self, key: str) -> tuple[bool, object]:
        """Return ``(hit, value)`` so a cached ``None`` is distinguishable from a miss."""
        with self._lock:
            row = self._db.execute(
                "SELECT value, expires_at FROM cache WHERE key = ?", (key,)
            ).fetchone()
        if row is None or row[1] < time.time():
            return False, None
        return True, json.loads(row[0])

    def cache_set(self, key: str, value) -> None:
        with self._lock, self._db:
            self._db.execute(
                "INSERT OR REPLACE INTO cache VALUES (?, ?, ?)",
                (key, json.dumps(value), time.time() + self.ttl),
            )

    def save_history(self, request: dict, response: dict) -> int:
        with self._lock, self._db:
            cur = self._db.execute(
                "INSERT INTO history (created_at, request, response) VALUES (?, ?, ?)",
                (time.time(), json.dumps(request), json.dumps(response)),
            )
            return int(cur.lastrowid)

    def recent_history(self, limit: int = 20) -> list[dict]:
        with self._lock:
            rows = self._db.execute(
                "SELECT id, created_at, request, response FROM history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {"id": r[0], "created_at": r[1], "request": json.loads(r[2]), "response": json.loads(r[3])}
            for r in rows
        ]
