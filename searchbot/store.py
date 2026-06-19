"""Persistencia de items ya vistos (SQLite) para avisar solo de novedades."""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path

from .models import Listing


class SeenStore:
    def __init__(self, path: str = "searchbot_state.db"):
        self._path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path)
        self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS seen (
                uid        TEXT PRIMARY KEY,
                source     TEXT,
                title      TEXT,
                url        TEXT,
                first_seen REAL
            )
            """
        )
        self._db.commit()

    def is_new(self, item: Listing) -> bool:
        cur = self._db.execute("SELECT 1 FROM seen WHERE uid = ?", (item.uid,))
        return cur.fetchone() is None

    def mark(self, item: Listing) -> None:
        self._db.execute(
            "INSERT OR IGNORE INTO seen (uid, source, title, url, first_seen) "
            "VALUES (?, ?, ?, ?, ?)",
            (item.uid, item.source, item.title, item.url, time.time()),
        )
        self._db.commit()

    def count(self) -> int:
        return self._db.execute("SELECT COUNT(*) FROM seen").fetchone()[0]

    def close(self) -> None:
        self._db.close()
