"""SQLite storage for leads."""

from __future__ import annotations

import csv
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    name       TEXT NOT NULL,
    email      TEXT NOT NULL,
    phone      TEXT,
    company    TEXT,
    message    TEXT NOT NULL,
    source     TEXT,
    status     TEXT NOT NULL DEFAULT 'new'
);
CREATE INDEX IF NOT EXISTS idx_leads_email ON leads(email);
"""

FIELDS = ["id", "created_at", "name", "email", "phone", "company", "message", "source", "status"]
STATUSES = ("new", "contacted", "won", "lost")


def now() -> datetime:
    return datetime.now(timezone.utc)


class Store:
    def __init__(self, path: str | Path):
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def add(self, lead: dict) -> int:
        cur = self.conn.execute(
            "INSERT INTO leads (created_at, name, email, phone, company, message, source) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (now().isoformat(timespec="seconds"), lead["name"], lead["email"], lead.get("phone"),
             lead.get("company"), lead["message"], lead.get("source")),
        )
        self.conn.commit()
        return cur.lastrowid

    def recent_duplicate(self, email: str, message: str, minutes: int = 10) -> bool:
        """True when the same person sent the same message a moment ago (double clicks, refreshes)."""
        since = (now() - timedelta(minutes=minutes)).isoformat(timespec="seconds")
        row = self.conn.execute(
            "SELECT 1 FROM leads WHERE email = ? AND message = ? AND created_at >= ? LIMIT 1", (email, message, since)
        ).fetchone()
        return row is not None

    def list(self, status: str | None = None, limit: int = 50) -> list[dict]:
        sql, args = "SELECT * FROM leads", []
        if status:
            sql, args = sql + " WHERE status = ?", [status]
        rows = self.conn.execute(sql + " ORDER BY id DESC LIMIT ?", [*args, limit]).fetchall()
        return [dict(r) for r in rows]

    def set_status(self, lead_id: int, status: str) -> bool:
        if status not in STATUSES:
            raise ValueError(f"status must be one of {', '.join(STATUSES)}")
        cur = self.conn.execute("UPDATE leads SET status = ? WHERE id = ?", (status, lead_id))
        self.conn.commit()
        return cur.rowcount == 1

    def export_csv(self, path: str | Path) -> int:
        rows = self.conn.execute("SELECT * FROM leads ORDER BY id").fetchall()
        # utf-8-sig so Excel opens accents (ç, ã, é) correctly
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(FIELDS)
            writer.writerows([[r[k] for k in FIELDS] for r in rows])
        return len(rows)
