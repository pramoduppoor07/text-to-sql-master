"""Deterministic SQL validation (no LLM): parse, whitelist and schema checks.

Every rejection returns a human-readable error string. That string is appended
to the agent's error history and fed back to the LLM on the next attempt —
this is the first half of the self-correction loop.
"""
from __future__ import annotations

from typing import Any, Optional

import sqlglot
from sqlglot import exp


def validate_sql_statement(sql: str, tables: dict[str, set[str]]) -> Optional[str]:
    """Validate a SQL string against the known schema.

    Returns ``None`` when the statement is acceptable, otherwise an error
    message describing the problem.
    """
    if not sql or not sql.strip():
        return "The SQL query is empty."

    try:
        statements = [s for s in sqlglot.parse(sql, "sqlite") if s is not None]
    except Exception as exc:  # sqlglot raises ParseError and friends
        return f"SQL parse error: {exc}"

    if len(statements) != 1:
        return (
            f"Expected exactly one SQL statement, got {len(statements)}. "
            "Only a single SELECT statement is allowed."
        )

    stmt = _unwrap_root(statements[0])

    if not _is_select(stmt):
        return (
            f"Only read-only SELECT statements are allowed; got "
            f"'{_statement_kind(stmt)}'. Rewrite the answer as a single SELECT query."
        )

    # CTE names introduce new (valid) table references.
    cte_names = {cte.alias_or_name.lower() for cte in stmt.find_all(exp.CTE)}

    # ---- table references must exist -------------------------------------
    for table in stmt.find_all(exp.Table):
        name = table.name
        if not name:
            continue
        if name.lower() in cte_names or name in tables:
            continue
        available = ", ".join(sorted(tables))
        return f"Unknown table '{name}'. Available tables: {available}."

    # ---- qualified column references must exist ---------------------------
    # Unqualified columns are deliberately left for SQLite itself to judge:
    # SELECT aliases and CTE columns make strict checks prone to false rejections.
    alias_map = _build_alias_map(stmt, cte_names)
    for column in stmt.find_all(exp.Column):
        qualifier = column.table
        if not qualifier:
            continue
        resolved = alias_map.get(qualifier.lower())
        if resolved is None or resolved in cte_names:
            continue  # CTE or subquery alias — let the database decide
        allowed = tables.get(resolved, set())
        if column.name not in allowed:
            return (
                f"Column '{column.name}' does not exist in table '{resolved}'. "
                f"Columns of '{resolved}': {', '.join(sorted(allowed))}."
            )

    return None


def _unwrap_root(stmt: exp.Expression) -> exp.Expression:
    """Strip parentheses / subquery wrappers around the root statement."""
    while isinstance(stmt, (exp.Paren, exp.Subquery)):
        inner = stmt.this
        if inner is None:
            break
        stmt = inner
    return stmt


def _is_select(stmt: exp.Expression) -> bool:
    allowed_classes = [exp.Select]
    for attr in ("SetOperation", "Union", "Intersect", "Except", "Subtract"):
        cls = getattr(exp, attr, None)
        if isinstance(cls, type) and cls not in allowed_classes:
            allowed_classes.append(cls)
    return isinstance(stmt, tuple(allowed_classes))


def _statement_kind(stmt: exp.Expression) -> str:
    return getattr(stmt, "key", "unknown").upper()


def _build_alias_map(stmt: exp.Expression, cte_names: set[str]) -> dict[str, str]:
    """Map table aliases (and CTE names) to the tables they refer to."""
    alias_map: dict[str, str] = {}
    for cte in stmt.find_all(exp.CTE):
        alias = cte.alias_or_name.lower()
        alias_map[alias] = alias  # self-reference; callers treat it as a CTE
    for table in stmt.find_all(exp.Table):
        name = table.name.lower()
        if name:
            alias_map[table.alias_or_name.lower()] = name
    return alias_map
