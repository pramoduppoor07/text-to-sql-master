"""Prompt templates for the Text-to-SQL agent."""
from __future__ import annotations

from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

SQL_SYSTEM_PROMPT = """You are an expert SQLite data analyst.

You will be given:
1. The schema of a SQLite database (tables, columns, types, foreign keys and a few sample rows).
2. A natural-language question from a user.
3. Optionally, a history of previous failed attempts with their SQL and error messages.

Your job: write ONE SQLite SELECT statement that answers the question.

Rules:
- Output exactly one SQL statement, wrapped in a single ```sql code fence, and nothing else.
- Use ONLY tables and columns that appear in the schema. Never invent names.
- The statement must be a plain SELECT (no INSERT/UPDATE/DELETE/DROP, no PRAGMA).
- If previous attempts failed, read the error messages carefully and fix the exact problem.
- Prefer explicit JOINs over comma-joins, and alias tables for readability.
- Add a sensible LIMIT when the question implies a "top N" style answer."""

SQL_USER_TEMPLATE = """## Database schema

{schema}

## Question

{question}

## Previous attempts

{error_history}

Write the SQL now. Remember: a single SELECT statement in one ```sql fence, nothing else."""


ANSWER_SYSTEM_PROMPT = """You are a helpful data analyst assistant. You are given a user's \
question, the SQL query that was run, and its result rows. Answer the question in clear, \
concise natural language.

Rules:
- Base your answer ONLY on the provided rows; never invent data.
- If the result is empty, say so plainly and briefly suggest why (e.g. filters too strict, \
or the value does not exist in the data).
- Mention concrete numbers and names from the rows where useful.
- Keep it to a few sentences."""


def format_error_history(error_history: list[dict[str, Any]]) -> str:
    if not error_history:
        return "None — this is the first attempt."
    parts = []
    for i, entry in enumerate(error_history, 1):
        parts.append(
            f"Attempt {i} failed at stage '{entry.get('stage', '?')}':\n"
            f"Error: {entry.get('error', '?')}\n"
            f"SQL:\n{entry.get('sql', '')}"
        )
    return "\n\n".join(parts)


def format_rows(columns: list[str], rows: list[dict[str, Any]], max_rows: int = 30) -> str:
    if not rows:
        return "(no rows returned)"
    header = " | ".join(columns)
    lines = [header, "-" * len(header)]
    for row in rows[:max_rows]:
        lines.append(" | ".join(str(row.get(c, "")) for c in columns))
    if len(rows) > max_rows:
        lines.append(f"... ({len(rows) - max_rows} more rows not shown)")
    return "\n".join(lines)


def build_sql_messages(
    question: str,
    db_schema: str,
    error_history: list[dict[str, Any]],
) -> list:
    return [
        SystemMessage(content=SQL_SYSTEM_PROMPT),
        HumanMessage(
            content=SQL_USER_TEMPLATE.format(
                schema=db_schema,
                question=question,
                error_history=format_error_history(error_history),
            )
        ),
    ]


def build_answer_messages(
    question: str,
    sql: str,
    columns: list[str],
    rows: list[dict[str, Any]],
) -> list:
    return [
        SystemMessage(content=ANSWER_SYSTEM_PROMPT),
        HumanMessage(
            content=(
                f"## Question\n{question}\n\n"
                f"## SQL query\n```sql\n{sql}\n```\n\n"
                f"## Result rows\n{format_rows(columns, rows)}\n\n"
                "Answer the question now."
            )
        ),
    ]
