"""Thread-safe SQLite store for PPOB orders and idempotent webhook events."""

from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True, slots=True)
class OrderRecord:
    """Persisted top-up order record."""

    ref_id: str
    game: str
    user_id: str
    zone_id: str
    sku: str
    amount_idr: int
    status: str
    provider: str
    sn: str
    message: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize order record to a dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class WebhookApplyResult:
    """Outcome of applying an idempotent webhook update to an order."""

    found: bool
    already_processed: bool
    order: OrderRecord | None


class OrderStore:
    """SQLite-backed order and webhook audit repository."""

    def __init__(self, db_path: str = ":memory:") -> None:
        self._db_path = db_path
        self._lock = threading.RLock()
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS orders (
                    ref_id TEXT PRIMARY KEY,
                    game TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    zone_id TEXT NOT NULL DEFAULT '',
                    sku TEXT NOT NULL,
                    amount_idr INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    sn TEXT NOT NULL DEFAULT '',
                    message TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS webhook_events (
                    event_id TEXT PRIMARY KEY,
                    ref_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    signature_valid INTEGER NOT NULL,
                    payload_json TEXT NOT NULL,
                    received_at TEXT NOT NULL
                )
                """
            )

    @staticmethod
    def _row_to_order(row: sqlite3.Row) -> OrderRecord:
        return OrderRecord(
            ref_id=row["ref_id"],
            game=row["game"],
            user_id=row["user_id"],
            zone_id=row["zone_id"],
            sku=row["sku"],
            amount_idr=int(row["amount_idr"]),
            status=row["status"],
            provider=row["provider"],
            sn=row["sn"],
            message=row["message"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create_order(
        self,
        *,
        ref_id: str,
        game: str,
        user_id: str,
        zone_id: str,
        sku: str,
        amount_idr: int,
        status: str,
        provider: str,
        sn: str = "",
        message: str = "",
    ) -> OrderRecord:
        """Insert a new order row and return the persisted ``OrderRecord``."""
        now = _utc_now_iso()
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO orders (
                    ref_id, game, user_id, zone_id, sku, amount_idr,
                    status, provider, sn, message, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (ref_id, game, user_id, zone_id, sku, amount_idr, status, provider, sn, message, now, now),
            )
        order = self.get_order(ref_id)
        assert order is not None
        return order

    def get_order(self, ref_id: str) -> OrderRecord | None:
        """Fetch an order by ``ref_id``, returning ``None`` when absent."""
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM orders WHERE ref_id = ?",
                (ref_id,),
            ).fetchone()
        return None if row is None else self._row_to_order(row)

    def list_orders(self, limit: int = 50) -> list[OrderRecord]:
        """Return newest orders first, capped at ``limit``."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM orders ORDER BY created_at DESC LIMIT ?",
                (max(1, min(limit, 200)),),
            ).fetchall()
        return [self._row_to_order(row) for row in rows]

    def list_webhook_events(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return recent webhook audit entries."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM webhook_events ORDER BY received_at DESC LIMIT ?",
                (max(1, min(limit, 200)),),
            ).fetchall()
        return [
            {
                "event_id": row["event_id"],
                "ref_id": row["ref_id"],
                "status": row["status"],
                "signature_valid": bool(row["signature_valid"]),
                "payload": json.loads(row["payload_json"]),
                "received_at": row["received_at"],
            }
            for row in rows
        ]

    def apply_webhook_update(
        self,
        *,
        event_id: str,
        ref_id: str,
        status: str,
        sn: str,
        message: str,
        payload_json: str,
        signature_valid: bool = True,
    ) -> WebhookApplyResult:
        """Idempotently record a webhook event and update the target order."""
        now = _utc_now_iso()
        with self._lock, self._conn:
            existing_event = self._conn.execute(
                "SELECT event_id FROM webhook_events WHERE event_id = ?",
                (event_id,),
            ).fetchone()
            if existing_event is not None:
                return WebhookApplyResult(
                    found=self.get_order(ref_id) is not None,
                    already_processed=True,
                    order=self.get_order(ref_id),
                )

            order = self.get_order(ref_id)
            if order is None:
                return WebhookApplyResult(found=False, already_processed=False, order=None)

            self._conn.execute(
                """
                INSERT INTO webhook_events (
                    event_id, ref_id, status, signature_valid, payload_json, received_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (event_id, ref_id, status, int(signature_valid), payload_json, now),
            )
            self._conn.execute(
                """
                UPDATE orders
                SET status = ?,
                    sn = CASE WHEN ? != '' THEN ? ELSE sn END,
                    message = CASE WHEN ? != '' THEN ? ELSE message END,
                    updated_at = ?
                WHERE ref_id = ?
                """,
                (status, sn, sn, message, message, now, ref_id),
            )

        updated = self.get_order(ref_id)
        return WebhookApplyResult(found=True, already_processed=False, order=updated)

    def close(self) -> None:
        """Close the underlying SQLite connection."""
        with self._lock:
            self._conn.close()
