"""LangGraph wiring: generate → validate → execute, with a self-correction loop.

    START → load_schema → generate_sql → validate_sql ─┬─ ok → execute_sql ─┬─ ok → answer → END
                          ^                             └─ err ┘     │ err │
                          └──────────── retry < max_attempts <────────┘     └─ attempts
                                                                        exhausted → fail → END

Retry invariant: every ``generate_sql`` call increments ``attempts`` and every
failed check appends exactly one entry to ``error_history``. The current
attempt failed iff ``len(error_history) >= attempts``.
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from app.agent import nodes
from app.agent.state import AgentState
from app.config import settings


def _current_attempt_failed(state: AgentState) -> bool:
    return len(state.get("error_history") or []) >= state.get("attempts", 0)


def _route_after_validation(state: AgentState) -> str:
    if _current_attempt_failed(state):
        if state.get("attempts", 0) >= settings.max_attempts:
            return "fail"
        return "generate_sql"
    return "execute_sql"


def _route_after_execution(state: AgentState) -> str:
    if _current_attempt_failed(state):
        if state.get("attempts", 0) >= settings.max_attempts:
            return "fail"
        return "generate_sql"
    return "answer"


def build_graph():
    builder = StateGraph(AgentState)
    builder.add_node("load_schema", nodes.load_schema)
    builder.add_node("generate_sql", nodes.generate_sql)
    builder.add_node("validate_sql", nodes.validate_sql)
    builder.add_node("execute_sql", nodes.execute_sql)
    builder.add_node("answer", nodes.answer)
    builder.add_node("fail", nodes.fail)

    builder.add_edge(START, "load_schema")
    builder.add_edge("load_schema", "generate_sql")
    builder.add_edge("generate_sql", "validate_sql")
    builder.add_conditional_edges("validate_sql", _route_after_validation)
    builder.add_conditional_edges("execute_sql", _route_after_execution)
    builder.add_edge("answer", END)
    builder.add_edge("fail", END)

    return builder.compile()


graph = build_graph()


def run_agent_sync(question: str) -> dict:
    return graph.invoke({"question": question})


async def run_agent(question: str) -> dict:
    return await graph.ainvoke({"question": question})
