"""Simple SQLite wrapper untuk transaksi keuangan."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterable

DB_PATH = Path(__file__).parent / "finance.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS transactions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    type        TEXT    NOT NULL CHECK(type IN ('income', 'expense')),
    amount      REAL    NOT NULL,
    description TEXT    NOT NULL DEFAULT '',
    category    TEXT    NOT NULL DEFAULT 'lainnya',
    occurred_at TEXT    NOT NULL,
    receipt_path TEXT,
    ocr_raw     TEXT,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);
"""


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(SCHEMA)


def insert_transaction(
    *,
    type_: str,
    amount: float,
    description: str = "",
    category: str = "lainnya",
    occurred_at: str | None = None,
    receipt_path: str | None = None,
    ocr_raw: str | None = None,
) -> int:
    if type_ not in ("income", "expense"):
        raise ValueError("type must be 'income' or 'expense'")
    if occurred_at is None:
        occurred_at = datetime.now().strftime("%Y-%m-%d")

    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO transactions
                (type, amount, description, category, occurred_at, receipt_path, ocr_raw)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (type_, amount, description, category, occurred_at, receipt_path, ocr_raw),
        )
        return cur.lastrowid


def list_transactions(limit: int = 200) -> Iterable[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, type, amount, description, category,
                   occurred_at, receipt_path, created_at
            FROM transactions
            ORDER BY occurred_at DESC, id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


def delete_transaction(transaction_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM transactions WHERE id = ?", (transaction_id,))


def summary() -> dict:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN type='income'  THEN amount END), 0) AS total_income,
                COALESCE(SUM(CASE WHEN type='expense' THEN amount END), 0) AS total_expense
            FROM transactions
            """
        ).fetchone()
        income = row["total_income"] or 0
        expense = row["total_expense"] or 0
        return {
            "total_income": income,
            "total_expense": expense,
            "balance": income - expense,
        }
