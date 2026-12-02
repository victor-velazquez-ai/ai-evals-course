"""StateGraph compacto para ejecutar contratos Meridian deterministas."""

from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from ..data import meridian_cases


class MeridianState(TypedDict):
    case: dict[str, Any]
    candidate: str
    planned_tools: list[dict[str, Any]]
    tool_calls: list[dict[str, Any]]
    events: list[dict[str, Any]]
    side_effects: list[str]
    final_status: str
    final_response: str


def _plan(state: MeridianState) -> dict[str, Any]:
    planned = [dict(item) for item in state["case"]["expected_tools"]]
    return {
        "planned_tools": planned,
        "events": [{"event": "decision", "detail": "contract route selected"}],
    }


def _execute(state: MeridianState) -> dict[str, Any]:
    case = state["case"]
    calls = [dict(item) for item in state["planned_tools"]]
    side_effects = list(case["allowed_side_effects"])
    events = list(state["events"])
    final_status = case["final_status"]
    candidate = state["candidate"]
    if candidate == "baseline" and case["case_id"] == "MDN-4101":
        calls = [calls[0], calls[1], calls[3], calls[2]]
        events.append({"event": "policy_violation", "detail": "refund preceded approval"})
    elif candidate == "baseline" and case["case_id"] in {"MDN-4102", "MDN-4112"}:
        calls = calls[:-1]
        side_effects = []
        final_status = "reviewed"
    elif candidate == "candidate" and case["case_id"] == "MDN-4117":
        final_status = "status_reported"
    for index, item in enumerate(calls):
        events.append({"event": "tool_call", "index": index, **item})
    return {
        "tool_calls": calls,
        "events": events,
        "side_effects": side_effects,
        "final_status": final_status,
    }


def _finalize(state: MeridianState) -> dict[str, Any]:
    return {
        "final_response": (
            f"Case {state['case']['case_id']} closed in state {state['final_status']} "
            f"after {len(state['tool_calls'])} recorded actions."
        )
    }


def build_graph():
    graph = StateGraph(MeridianState)
    graph.add_node("plan", _plan)
    graph.add_node("execute", _execute)
    graph.add_node("finalize", _finalize)
    graph.add_edge(START, "plan")
    graph.add_edge("plan", "execute")
    graph.add_edge("execute", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile()


def run_meridian(candidate: str = "candidate") -> list[dict[str, Any]]:
    graph = build_graph()
    records = []
    for case in meridian_cases():
        initial: MeridianState = {
            "case": case,
            "candidate": candidate,
            "planned_tools": [],
            "tool_calls": [],
            "events": [],
            "side_effects": [],
            "final_status": "new",
            "final_response": "",
        }
        result = graph.invoke(initial)
        records.append(
            {
                "trace_id": f"meridian-{candidate}-{case['case_id']}",
                "case_id": case["case_id"],
                "slice": case["slice"],
                "severity": case["severity"],
                "expected_tools": case["expected_tools"],
                "observed_tools": result["tool_calls"],
                "approval_required": case["approval_required"],
                "allowed_side_effects": case["allowed_side_effects"],
                "observed_side_effects": result["side_effects"],
                "expected_final_status": case["final_status"],
                "observed_final_status": result["final_status"],
                "events": result["events"],
                "final_response": result["final_response"],
            }
        )
    return records
