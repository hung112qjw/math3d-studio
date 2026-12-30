"""SHA-256 prompt cache supporting local SQLite (default) and optional Upstash Redis REST."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
from pathlib import Path
from typing import Any

import httpx

from app.config import Settings


def normalize_problem_text(text: str) -> str:
    s = text.strip().lower()
    s = re.sub(r"\s+", " ", s)
    s = s.replace("√", "sqrt").replace("⊥", " perp ").replace("−", "-")
    return s


def hash_problem_text(text: str) -> str:
    norm = normalize_problem_text(text)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


class MathCache:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._db_path: Path = settings.resolved_cache_path
        self._upstash_url = settings.upstash_redis_rest_url.strip().rstrip("/")
        self._upstash_token = settings.upstash_redis_rest_token.strip()
        self._init_sqlite()

    @property
    def backend_name(self) -> str:
        if self._upstash_url and self._upstash_token:
            return "upstash-redis+sqlite"
        return "sqlite-local"

    def _init_sqlite(self) -> None:
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS dsl_cache (
                    cache_key TEXT PRIMARY KEY,
                    dsl_json TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
                """
            )
            conn.commit()

    async def get(self, key: str) -> tuple[dict[str, Any], str] | None:
        # 1. Try Upstash Redis if configured
        if self._upstash_url and self._upstash_token:
            try:
                async with httpx.AsyncClient(timeout=3.0) as client:
                    resp = await client.get(
                        f"{self._upstash_url}/get/math3d:{key}",
                        headers={"Authorization": f"Bearer {self._upstash_token}"},
                    )
                    if resp.status_code == 200:
                        raw = resp.json().get("result")
                        if raw:
                            payload = json.loads(raw)
                            return payload["dsl"], payload.get("provider", "cache")
            except Exception:
                pass

        # 2. Local SQLite fallback
        try:
            with sqlite3.connect(self._db_path) as conn:
                row = conn.execute(
                    "SELECT dsl_json, provider FROM dsl_cache WHERE cache_key = ?",
                    (key,),
                ).fetchone()
                if row:
                    parsed = json.loads(row[0])
                    if isinstance(parsed, dict):
                        return parsed, str(row[1])
        except (json.JSONDecodeError, TypeError, ValueError, sqlite3.Error):
            return None
        return None

    async def set(self, key: str, dsl: dict[str, Any], provider: str) -> None:
        now = time.time()
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO dsl_cache (cache_key, dsl_json, provider, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (key, json.dumps(dsl, ensure_ascii=False), provider, now),
            )
            conn.commit()

        if self._upstash_url and self._upstash_token:
            try:
                payload = json.dumps({"dsl": dsl, "provider": provider}, ensure_ascii=False)
                async with httpx.AsyncClient(timeout=3.0) as client:
                    await client.post(
                        f"{self._upstash_url}/set/math3d:{key}",
                        headers={"Authorization": f"Bearer {self._upstash_token}"},
                        content=payload,
                    )
            except Exception:
                pass

    def clear(self) -> int:
        with sqlite3.connect(self._db_path) as conn:
            cur = conn.execute("DELETE FROM dsl_cache")
            conn.commit()
            return cur.rowcount or 0
