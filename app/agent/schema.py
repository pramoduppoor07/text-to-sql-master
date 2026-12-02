"""Reflect the SQLite schema and serialize it for LLM prompts."""
from __future__ import annotations

from functools import lru_cache
from typing import Any

from sqlalchemy import create_engine, inspect, text


@lru_cache(maxsize=8)
def schema_snapshot(db_path: str) -> dict[str, Any]:
    """Return ``{table: {columns, foreign_keys, sample_rows}}`` for the database.

    The connection is opened read-only, so reflection can never mutate data.
    """
    engine = create_engine(f"sqlite:///file:{db_path}?mode=ro&uri=true")
    try:
        insp = inspect(engine)
        tables: dict[str, Any] = {}
        with engine.connect() as conn:
            for name in insp.get_table_names():
                columns = [
                    {
                        "name": col["name"],
                        "type": str(col["type"]),
                        "nullable": bool(col.get("nullable", True)),
                        "primary_key": bool(col.get("primary_key", False)),
                    }
                    for col in insp.get_columns(name)
                ]
                foreign_keys = [
                    {
                        "columns": fk.get("constrained_columns") or [],
                        "referred_table": fk.get("referred_table"),
                        "referred_columns": fk.get("referred_columns") or [],
                    }
                    for fk in insp.get_foreign_keys(name)
                ]
                sample_rows = [
                    dict(row._mapping)
                    for row in conn.execute(text(f'SELECT * FROM "{name}" LIMIT 3'))
                ]
                tables[name] = {
                    "columns": columns,
                    "foreign_keys": foreign_keys,
                    "sample_rows": sample_rows,
                }
        return tables
    finally:
        engine.dispose()


def table_columns(tables: dict[str, Any]) -> dict[str, set[str]]:
    """Flatten the snapshot into ``{table_name: {column_names}}`` for validation."""
    return {
        name: {col["name"] for col in info["columns"]}
        for name, info in tables.items()
    }


def serialize_schema(tables: dict[str, Any]) -> str:
    """Render the schema as compact text for the LLM prompt."""
    lines = ["DATABASE SCHEMA", "==============="]
    for name, info in tables.items():
        cols = ", ".join(f"{col['name']} {col['type']}" for col in info["columns"])
        lines.append(f"TABLE {name} ({cols})")
        for fk in info["foreign_keys"]:
            lines.append(
                f"  FOREIGN KEY: {', '.join(fk['columns'])} -> "
                f"{fk['referred_table']}.{', '.join(fk['referred_columns'])}"
            )
        if info["sample_rows"]:
            lines.append("  SAMPLE ROWS:")
            for row in info["sample_rows"]:
                values = ", ".join(f"{k}={v!r}" for k, v in row.items())
                lines.append(f"    ({values})")
        lines.append("")
    return "\n".join(lines)
