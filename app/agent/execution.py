"""Read-only, time-boxed SQL execution against SQLite.

Guardrails:
- the connection is opened with ``mode=ro`` so writes fail at the driver level,
- a progress-handler deadline aborts queries that run too long,
- results are capped at ``row_limit`` rows (with a truncation flag).
"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path

import sqlglot
from sqlglot import exp


class QueryTimeoutError(TimeoutError):
    """Raised when a query exceeds the configured time budget."""


def enforce_row_limit(sql: str, limit: int) -> str:
    """Best-effort: append a LIMIT to a bare SELECT so it cannot scan unbounded."""
    try:
        statements = [s for s in sqlglot.parse(sql, "sqlite") if s is not None]
        if len(statements) != 1 or not isinstance(statements[0], exp.Select):
            return sql
        stmt = statements[0]
        if stmt.args.get("limit") is not None:
            return sql
        return stmt.limit(limit + 1).sql(dialect="sqlite")
    except Exception:
        return sql


def run_readonly_query(
    sql: str,
    db_path: str,
    row_limit: int = 100,
    timeout: float = 10.0,
) -> tuple[list[str], list[dict], bool]:
    """Execute a SELECT against a read-only SQLite connection.

    Returns ``(columns, rows_as_dicts, truncated)``.
    Raises ``sqlite3.Error`` on failure and ``QueryTimeoutError`` when the
    time budget is exceeded.
    """
    path = Path(db_path).resolve()
    conn = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
    try:
        deadline = time.monotonic() + timeout

        def _deadline_guard() -> int:
            return 1 if time.monotonic() > deadline else 0

        # Called every ~10k VDBE operations; returning 1 aborts the query.
        conn.set_progress_handler(_deadline_guard, 10_000)
        conn.row_factory = sqlite3.Row
        cursor = conn.execute(sql)
        fetched = cursor.fetchmany(row_limit + 1)
        truncated = len(fetched) > row_limit
        rows = [dict(row) for row in fetched[:row_limit]]
        columns = [d[0] for d in cursor.description] if cursor.description else []
        return columns, rows, truncated
    except sqlite3.OperationalError as exc:
        if "interrupted" in str(exc).lower():
            raise QueryTimeoutError(
                f"Query exceeded the {timeout:.1f}s time budget and was aborted."
            ) from exc
        raise
    finally:
        conn.close()
