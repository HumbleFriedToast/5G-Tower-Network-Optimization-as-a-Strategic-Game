from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from app.simulation.models import Scenario


class ScenarioRepository:
    def __init__(self, path: str | Path = "data/scenarios.sqlite") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def _initialize(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS scenarios (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def save(self, scenario: Scenario) -> dict:
        payload = json.dumps(scenario.to_dict())
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO scenarios(name, payload)
                VALUES(?, ?)
                ON CONFLICT(name) DO UPDATE SET payload=excluded.payload, updated_at=CURRENT_TIMESTAMP
                """,
                (scenario.name, payload),
            )
        return {"name": scenario.name, "status": "saved"}

    def list(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute("SELECT name, created_at, updated_at FROM scenarios ORDER BY updated_at DESC").fetchall()
        return [{"name": name, "created_at": created, "updated_at": updated} for name, created, updated in rows]

    def load(self, name: str) -> Scenario:
        with self._connect() as conn:
            row = conn.execute("SELECT payload FROM scenarios WHERE name = ?", (name,)).fetchone()
        if not row:
            raise KeyError(f"Scenario '{name}' was not found")
        return Scenario.from_dict(json.loads(row[0]))

