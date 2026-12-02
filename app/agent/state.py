"""LangGraph agent state definition."""
from __future__ import annotations

from typing import Any, TypedDict


class ErrorEntry(TypedDict):
    """One failed attempt, fed back to the LLM for self-correction."""

    stage: str  # "validate" | "execute" | "execute_empty"
    sql: str
    error: str


class AgentState(TypedDict, total=False):
    question: str
    db_schema: str
    sql_query: str
    error_history: list[ErrorEntry]
    attempts: int
    columns: list[str]
    rows: list[dict[str, Any]]
    truncated: bool
    answer: str
    failed: bool
