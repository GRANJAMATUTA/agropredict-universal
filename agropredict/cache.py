"""Cache local SQLite para reduzir chamadas às APIs públicas."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional


class SQLiteCache:
    def __init__(self, path: str | Path, ttl_hours: float = 24) -> None:
        self.path = str(path)
        self.ttl = timedelta(hours=float(ttl_hours))
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _init_schema(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS api_cache (
                    cache_key TEXT PRIMARY KEY,
                    source TEXT NOT NULL,
                    url TEXT NOT NULL,
                    params_json TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    status_code INTEGER,
                    fetched_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_api_cache_expiry ON api_cache(expires_at);
                CREATE TABLE IF NOT EXISTS run_log (
                    run_id TEXT PRIMARY KEY,
                    started_at TEXT NOT NULL,
                    finished_at TEXT,
                    status TEXT NOT NULL,
                    summary_json TEXT
                );
                """
            )

    @staticmethod
    def make_key(source: str, url: str, params: Optional[Dict[str, Any]] = None) -> str:
        canonical = json.dumps(params or {}, sort_keys=True, ensure_ascii=False, default=str)
        raw = f"{source}|{url}|{canonical}".encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    def get(self, source: str, url: str, params: Optional[Dict[str, Any]] = None, allow_stale: bool = False) -> Optional[Dict[str, Any]]:
        key = self.make_key(source, url, params)
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM api_cache WHERE cache_key = ?", (key,)).fetchone()
        if row is None:
            return None
        expires_at = datetime.fromisoformat(row["expires_at"])
        if not allow_stale and expires_at < datetime.now(timezone.utc):
            return None
        try:
            payload = json.loads(row["payload_json"])
        except json.JSONDecodeError:
            payload = row["payload_json"]
        return {
            "source": row["source"],
            "url": row["url"],
            "params": json.loads(row["params_json"]),
            "payload": payload,
            "status_code": row["status_code"],
            "fetched_at": row["fetched_at"],
            "expires_at": row["expires_at"],
            "stale": expires_at < datetime.now(timezone.utc),
        }

    def set(self, source: str, url: str, params: Optional[Dict[str, Any]], payload: Any, status_code: Optional[int] = None, fetched_at: Optional[datetime] = None) -> None:
        fetched = fetched_at or datetime.now(timezone.utc)
        if fetched.tzinfo is None:
            fetched = fetched.replace(tzinfo=timezone.utc)
        expires = fetched + self.ttl
        params_json = json.dumps(params or {}, sort_keys=True, ensure_ascii=False, default=str)
        payload_json = json.dumps(payload, ensure_ascii=False, default=str)
        key = self.make_key(source, url, params)
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO api_cache(cache_key, source, url, params_json, payload_json, status_code, fetched_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                  payload_json=excluded.payload_json,
                  status_code=excluded.status_code,
                  fetched_at=excluded.fetched_at,
                  expires_at=excluded.expires_at
                """,
                (key, source, url, params_json, payload_json, status_code, fetched.isoformat(), expires.isoformat()),
            )

    def start_run(self, run_id: str, started_at: Optional[datetime] = None) -> None:
        started = (started_at or datetime.now(timezone.utc)).isoformat()
        with self._connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO run_log(run_id, started_at, status) VALUES (?, ?, ?)",
                (run_id, started, "running"),
            )

    def finish_run(self, run_id: str, status: str, summary: Dict[str, Any], finished_at: Optional[datetime] = None) -> None:
        finished = (finished_at or datetime.now(timezone.utc)).isoformat()
        with self._connect() as connection:
            connection.execute(
                "UPDATE run_log SET finished_at = ?, status = ?, summary_json = ? WHERE run_id = ?",
                (finished, status, json.dumps(summary, ensure_ascii=False, default=str), run_id),
            )

    def purge_expired(self) -> int:
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM api_cache WHERE expires_at < ?", (datetime.now(timezone.utc).isoformat(),))
            return cursor.rowcount
