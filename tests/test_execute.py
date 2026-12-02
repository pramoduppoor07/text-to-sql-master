"""Unit tests for read-only, time-boxed query execution (no LLM needed)."""
import sqlite3

import pytest

from app.agent.execution import QueryTimeoutError, run_readonly_query


def test_basic_select(db_path):
    columns, rows, truncated = run_readonly_query(
        "SELECT name FROM genres ORDER BY name", str(db_path)
    )
    assert columns == ["name"]
    assert len(rows) > 0
    assert all(isinstance(r, dict) for r in rows)
    assert truncated is False


def test_row_limit_and_truncation(db_path):
    columns, rows, truncated = run_readonly_query(
        "SELECT name FROM tracks", str(db_path), row_limit=10
    )
    assert len(rows) == 10
    assert truncated is True


def test_no_truncation_when_fewer_rows(db_path):
    _, rows, truncated = run_readonly_query(
        "SELECT name FROM artists", str(db_path), row_limit=500
    )
    assert truncated is False
    assert len(rows) > 10


def test_readonly_connection_rejects_insert(db_path):
    with pytest.raises(sqlite3.OperationalError):
        run_readonly_query("INSERT INTO genres (name) VALUES ('Ska')", str(db_path))


def test_readonly_connection_rejects_delete(db_path):
    with pytest.raises(sqlite3.OperationalError):
        run_readonly_query("DELETE FROM genres", str(db_path))


def test_timeout_aborts_long_query(db_path):
    with pytest.raises(QueryTimeoutError):
        run_readonly_query(
            "SELECT COUNT(*) FROM tracks a, tracks b, tracks c",
            str(db_path),
            row_limit=5,
            timeout=0.3,
        )
