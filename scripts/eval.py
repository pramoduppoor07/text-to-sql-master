"""Run the evaluation set against the agent.

Usage (from the project root, with a working LLM configuration):

    python scripts/eval.py

Comparison is fuzzy: a case passes when the agent's rows contain the same
sets of values as the reference SQL's rows (column names and row order are
ignored, since those are free choices of the generator).
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent.execution import run_readonly_query  # noqa: E402
from app.agent.graph import run_agent  # noqa: E402
from app.config import settings  # noqa: E402


def _run_reference(sql: str) -> list[dict]:
    _, rows, _ = run_readonly_query(
        sql, str(settings.resolved_database_path), row_limit=500, timeout=15.0
    )
    return rows


def _canonical(rows: list[dict]) -> list:
    """Order-insensitive, column-name-insensitive view of a result set."""
    return sorted(
        frozenset(str(value) for value in row.values()) for row in rows
    )


async def main() -> None:
    eval_path = Path(__file__).resolve().parents[1] / "tests" / "eval_questions.yaml"
    cases = yaml.safe_load(eval_path.read_text(encoding="utf-8"))

    passed = 0
    for i, case in enumerate(cases, 1):
        question = case["question"]
        expected = _canonical(_run_reference(case["expected_sql"]))
        state = await run_agent(question)
        got = _canonical(state.get("rows") or [])
        ok = got == expected
        passed += ok
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] ({i}/{len(cases)}) {question}")
        if not ok:
            print(f"         sql: {state.get('sql_query')}")
            history = state.get("error_history") or []
            print(f"         attempts: {state.get('attempts')}, trace: {len(history)} error(s)")
            for entry in history:
                print(f"           - [{entry['stage']}] {entry['error']}")

    print(f"\n{passed}/{len(cases)} cases passed")
    sys.exit(0 if passed == len(cases) else 1)


if __name__ == "__main__":
    asyncio.run(main())
