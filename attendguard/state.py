"""Red Line State — SQLite dedupe, outbox, and history.

Handles idempotent alert sending via fingerprint dedupe,
outbox management for failed sends, and sent-alerts history.
All logic is deterministic and idempotent.
"""

from __future__ import annotations

import os
import sqlite3
from typing import Any

from .alerts import generate_fingerprint
from .models import Alert


class State:
    """SQLite state manager for alert dedupe and history."""

    def __init__(self, db_path: str = ".attendguard/state.db") -> None:
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self._conn = sqlite3.connect(db_path)
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS outbox (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fingerprint TEXT UNIQUE NOT NULL,
                student_id TEXT NOT NULL,
                alert_type TEXT NOT NULL,
                tier TEXT NOT NULL,
                sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                channel TEXT NOT NULL,
                attempt INTEGER DEFAULT 0
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fingerprint TEXT UNIQUE NOT NULL,
                student_id TEXT NOT NULL,
                alert_type TEXT NOT NULL,
                tier TEXT NOT NULL,
                sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                channel TEXT NOT NULL
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS config (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        # Store the secret (masked)
        self._conn.execute(
            "INSERT OR IGNORE INTO config (key, value) VALUES ('secret', '')"
        )
        self._conn.commit()

    @property
    def secret(self) -> str:
        """Get the ATTENDGUARD_SECRET from config or environment."""
        row = self._conn.execute(
            "SELECT value FROM config WHERE key = 'secret'"
        ).fetchone()
        if row and row[0]:
            return row[0]
        return os.environ.get("ATTENDGUARD_SECRET", "")

    @secret.setter
    def secret(self, value: str) -> None:
        """Set the ATTENDGUARD_SECRET in config."""
        self._conn.execute(
            "UPDATE config SET value = ? WHERE key = 'secret'", (value,)
        )
        self._conn.commit()

    def fingerprint_exists(self, fingerprint: str) -> bool:
        """Check if a fingerprint has already been sent (idempotency)."""
        row = self._conn.execute(
            "SELECT 1 FROM outbox WHERE fingerprint = ?", (fingerprint,)
        ).fetchone()
        if row:
            return True
        # Also check history
        row = self._conn.execute(
            "SELECT 1 FROM history WHERE fingerprint = ?", (fingerprint,)
        ).fetchone()
        return bool(row)

    def record_sent(self, alert: Alert, channel: str, force: bool = False) -> bool:
        """Record that an alert was sent.

        Returns True if the alert was recorded as sent (may be False if already existed
        and force=False).
        """
        fingerprint = alert.fingerprint
        if not fingerprint and hasattr(alert, "student_id") and hasattr(
            self, "secret"
        ) and self.secret:
            fingerprint = generate_fingerprint(
                self.secret, alert.student_id, alert.alert_type, ""
            )

        if not fingerprint:
            # No dedupe possible, always record
            pass

        if fingerprint and not force and self.fingerprint_exists(fingerprint):
            # Already sent, don't re-record
            return False

        if fingerprint:
            self._conn.execute(
                """
                INSERT OR IGNORE INTO outbox (fingerprint, student_id, alert_type, tier, channel, attempt)
                VALUES (?, ?, ?, ?, ?, 0)
                """,
                (
                    fingerprint,
                    alert.student_id,
                    alert.alert_type,
                    alert.tier,
                    channel,
                ),
            )
        self._conn.execute(
            """
            INSERT INTO history (fingerprint, student_id, alert_type, tier, channel)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                fingerprint,
                alert.student_id,
                alert.alert_type,
                alert.tier,
                channel,
            ),
        )
        self._conn.commit()
        return True

    def flush_outbox(self) -> int:
        """Flush all failed sends from outbox. Returns count of flushed records."""
        cursor = self._conn.execute("SELECT COUNT(*) FROM outbox")
        count = cursor.fetchone()[0]
        self._conn.execute("DELETE FROM outbox")
        self._conn.commit()
        return count

    def history_for_student(self, student_id: str) -> list[dict[str, Any]]:
        """Get sent alerts history for a student."""
        cursor = self._conn.execute(
            """
            SELECT fingerprint, alert_type, tier, sent_at, channel
            FROM history
            WHERE student_id = ?
            ORDER BY sent_at DESC
            """,
            (student_id,),
        )
        return [
            {
                "fingerprint": row[0],
                "alert_type": row[1],
                "tier": row[2],
                "sent_at": row[3],
                "channel": row[4],
            }
            for row in cursor.fetchall()
        ]

    def close(self) -> None:
        """Close the database connection."""
        self._conn.close()