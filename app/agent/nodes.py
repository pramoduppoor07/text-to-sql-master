"""LangGraph node implementations."""
from __future__ import annotations

import os
import re
from functools import lru_cache

from langchain.chat_models import init_chat_model

from app.agent import prompts
from app.agent.execution import run_readonly_query
from app.agent.schema import schema_snapshot, serialize_schema, table_columns
from app.agent.state import AgentState
from app.agent.validation import validate_sql_statement
from app.config import settings

_FENCE_RE = re.compile(r"```(?:sql)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)


def _create_groq_llm(model_name: str):
    """Initialize a Groq chat model via langchain-groq or Groq's OpenAI-compatible API."""
    api_key = settings.groq_api_key or os.environ.get("GROQ_API_KEY")
    kwargs: dict = {"temperature": settings.temperature}
    if api_key:
        kwargs["api_key"] = api_key

    try:
        return init_chat_model(f"groq:{model_name}", **kwargs)
    except ImportError as groq_exc:
        try:
            return init_chat_model(
                f"openai:{model_name}",
                base_url=settings.groq_base_url,
                **kwargs,
            )
        except ImportError as openai_exc:
            raise RuntimeError(
                "Groq support requires 'langchain-groq' (recommended) or 'langchain-openai'. "
                "Install with: pip install -e \".[groq]\""
            ) from (openai_exc or groq_exc)


@lru_cache(maxsize=1)
def get_llm():
    """Provider-agnostic chat model, driven by settings (e.g. 'groq:openai/gpt-oss-120b')."""
    model = settings.model.strip()
    if model.startswith("groq:"):
        return _create_groq_llm(model.split(":", 1)[1])
    if ":" not in model and (settings.groq_api_key or os.environ.get("GROQ_API_KEY")):
        return _create_groq_llm(model)
    return init_chat_model(model, temperature=settings.temperature)


def extract_sql(text: str) -> str:
    """Pull the SQL statement out of an LLM response (handles ```sql fences)."""
    match = _FENCE_RE.search(text)
    if match:
        return match.group(1).strip()
    return text.strip()


def _tables() -> dict[str, set[str]]:
    return table_columns(schema_snapshot(str(settings.resolved_database_path)))


def _append_error(state: AgentState, stage: str, error: str) -> dict:
    history = list(state.get("error_history") or [])
    history.append({"stage": stage, "sql": state.get("sql_query", ""), "error": error})
    return {"error_history": history}


# --------------------------------------------------------------------------
# Graph nodes
# --------------------------------------------------------------------------

def load_schema(state: AgentState) -> dict:
    """Reflect the SQLite schema and serialize it into the state."""
    tables = schema_snapshot(str(settings.resolved_database_path))
    return {"db_schema": serialize_schema(tables)}


def generate_sql(state: AgentState) -> dict:
    """Ask the LLM for SQL; on retries the error history is part of the prompt."""
    llm = get_llm()
    messages = prompts.build_sql_messages(
        question=state["question"],
        db_schema=state.get("db_schema", ""),
        error_history=state.get("error_history") or [],
    )
    response = llm.invoke(messages)
    return {
        "sql_query": extract_sql(str(response.content)),
        "attempts": state.get("attempts", 0) + 1,
    }


def validate_sql(state: AgentState) -> dict:
    """Deterministic checks: parse, SELECT-only whitelist, schema conformance."""
    error = validate_sql_statement(state.get("sql_query", ""), _tables())
    if error is None:
        return {}
    return _append_error(state, "validate", error)


def execute_sql(state: AgentState) -> dict:
    """Run the query on a read-only connection; any failure becomes feedback."""
    sql = state.get("sql_query", "")
    try:
        columns, rows, truncated = run_readonly_query(
            sql,
            str(settings.resolved_database_path),
            row_limit=settings.row_limit,
            timeout=settings.query_timeout_seconds,
        )
    except Exception as exc:  # noqa: BLE001 — every execution failure is correctable
        return _append_error(state, "execute", f"{type(exc).__name__}: {exc}")

    # Allow exactly one retry when a syntactically valid query returns 0 rows.
    if not rows and not any(
        entry["stage"] == "execute_empty" for entry in state.get("error_history") or []
    ):
        return _append_error(
            state,
            "execute_empty",
            "The query ran without errors but returned 0 rows. Check the filters, "
            "join conditions and literal values — one retry is allowed for this.",
        )

    return {"columns": columns, "rows": rows, "truncated": truncated}


def answer(state: AgentState) -> dict:
    """Summarize the result rows in natural language."""
    llm = get_llm()
    messages = prompts.build_answer_messages(
        question=state["question"],
        sql=state.get("sql_query", ""),
        columns=state.get("columns") or [],
        rows=state.get("rows") or [],
    )
    response = llm.invoke(messages)
    return {"answer": str(response.content).strip(), "failed": False}


def fail(state: AgentState) -> dict:
    """Terminal node: attempts exhausted, report the last error honestly."""
    history = state.get("error_history") or []
    last_error = history[-1]["error"] if history else "unknown error"
    return {
        "failed": True,
        "answer": (
            f"I couldn't produce a working SQL query after "
            f"{state.get('attempts', 0)} attempts. Last error: {last_error}"
        ),
    }
