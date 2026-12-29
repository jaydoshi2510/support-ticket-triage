"""SQLite storage for triaged tickets with SLA deadline tracking."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .classifier import SLA_HOURS, classify, route_for

SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    requester TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL,
    priority TEXT NOT NULL,
    score INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    assigned_team TEXT NOT NULL DEFAULT 'Service Desk',
    created_at TEXT NOT NULL,
    sla_deadline TEXT NOT NULL,
    resolved_at TEXT
);
"""


def _now() -> datetime:
    return datetime.now(timezone.utc)


class TicketStore:
    def __init__(self, db_path: str | Path = "tickets.db"):
        self.conn = sqlite3.connect(str(db_path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute(SCHEMA)
        self._migrate()
        self.conn.commit()

    def _migrate(self) -> None:
        """Add assigned_team to databases created before team routing."""
        columns = {row[1] for row in
                   self.conn.execute("PRAGMA table_info(tickets)")}
        if "assigned_team" not in columns:
            self.conn.execute(
                "ALTER TABLE tickets ADD COLUMN assigned_team TEXT"
                " NOT NULL DEFAULT 'Service Desk'")
            for ticket_id, category in self.conn.execute(
                    "SELECT id, category FROM tickets").fetchall():
                self.conn.execute(
                    "UPDATE tickets SET assigned_team = ? WHERE id = ?",
                    (route_for(category), ticket_id))

    def add(self, requester: str, subject: str, body: str = "",
            created_at: datetime | None = None) -> dict:
        result = classify(subject, body)
        created = created_at or _now()
        deadline = created + timedelta(hours=SLA_HOURS[result.priority])
        cur = self.conn.execute(
            "INSERT INTO tickets (requester, subject, body, category, priority,"
            " score, assigned_team, created_at, sla_deadline)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (requester, subject, body, result.category, result.priority,
             result.score, result.team, created.isoformat(),
             deadline.isoformat()),
        )
        self.conn.commit()
        return self.get(cur.lastrowid)

    def get(self, ticket_id: int) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
        return dict(row) if row else None

    def list_open(self, team: str | None = None) -> list[dict]:
        """Open tickets, highest score first, optionally for one team."""
        query = "SELECT * FROM tickets WHERE status = 'open'"
        params: tuple = ()
        if team:
            query += " AND assigned_team = ? COLLATE NOCASE"
            params = (team,)
        query += " ORDER BY score DESC, sla_deadline ASC"
        rows = self.conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    def resolve(self, ticket_id: int) -> dict | None:
        self.conn.execute(
            "UPDATE tickets SET status = 'resolved', resolved_at = ?"
            " WHERE id = ?", (_now().isoformat(), ticket_id))
        self.conn.commit()
        return self.get(ticket_id)

    def sla_report(self, now: datetime | None = None) -> dict:
        """Count open tickets by SLA state: breached, at risk (<2h), on track."""
        now = now or _now()
        report = {"breached": [], "at_risk": [], "on_track": []}
        for ticket in self.list_open():
            deadline = datetime.fromisoformat(ticket["sla_deadline"])
            remaining = deadline - now
            if remaining.total_seconds() < 0:
                report["breached"].append(ticket)
            elif remaining < timedelta(hours=2):
                report["at_risk"].append(ticket)
            else:
                report["on_track"].append(ticket)
        return report

    def stats(self) -> dict:
        rows = self.conn.execute(
            "SELECT category, priority, COUNT(*) AS n FROM tickets"
            " GROUP BY category, priority ORDER BY category, priority").fetchall()
        total = self.conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
        return {"total": total, "breakdown": [dict(r) for r in rows]}

    def close(self) -> None:
        self.conn.close()
