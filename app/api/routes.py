"""FastAPI routes: query endpoint and schema introspection."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.agent.graph import run_agent
from app.agent.schema import schema_snapshot
from app.config import settings

router = APIRouter()


class QueryRequest(BaseModel):
    question: str = Field(
        min_length=3,
        max_length=1000,
        examples=["Which genre has the most tracks?"],
    )


class ErrorTraceEntry(BaseModel):
    stage: str
    sql: str
    error: str


class QueryResponse(BaseModel):
    question: str
    answer: str
    sql: str | None = None
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    attempts: int = 0
    failed: bool = False
    error_trace: list[ErrorTraceEntry] = Field(default_factory=list)


def _json_safe(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


@router.post("/api/query", response_model=QueryResponse)
async def query(payload: QueryRequest) -> QueryResponse:
    """Run the self-correcting agent on a natural-language question."""
    try:
        final_state = await run_agent(payload.question)
    except Exception as exc:  # e.g. missing/invalid LLM credentials
        raise HTTPException(
            status_code=500, detail=f"Agent failed to run: {exc}"
        ) from exc

    rows = [
        {key: _json_safe(value) for key, value in row.items()}
        for row in final_state.get("rows") or []
    ]
    history = final_state.get("error_history") or []
    return QueryResponse(
        question=payload.question,
        answer=final_state.get("answer", ""),
        sql=final_state.get("sql_query"),
        columns=final_state.get("columns") or [],
        rows=rows,
        row_count=len(rows),
        truncated=bool(final_state.get("truncated", False)),
        attempts=final_state.get("attempts", 0),
        failed=bool(final_state.get("failed", False)),
        error_trace=[ErrorTraceEntry(**entry) for entry in history],
    )


@router.get("/api/schema")
async def get_schema() -> dict:
    """Return the reflected database schema (tables, columns, FKs, samples)."""
    tables = schema_snapshot(str(settings.resolved_database_path))
    return {"database": settings.resolved_database_path.name, "tables": tables}
