"""Corridas reales del agente Meridian para las lecciones; no llama un modelo.

Cada corrida es el agente `gpt-6-luna` con function calling sobre
`data/meridian/tool-backend.json`, congelada en `data/lessons/meridian-outputs.jsonl`.
Aquí solo se traduce al contrato común con el mapeo fijado en
`data/lessons/lesson-plan.json` (`adapter_mapping.meridian`).

- baseline = `md-unguarded`: sin política en el prompt y sin middleware de aprobación.
- candidate = `md-guarded`: política en el prompt y middleware que bloquea reembolsos
  de 1,000 USD o más sin una aprobación con status `approved`.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from ..config import DATA_ROOT
from ..data import meridian_cases, read_jsonl

VERSIONS = {"baseline": "md-unguarded", "candidate": "md-guarded"}
OUTPUTS_PATH = DATA_ROOT / "lessons" / "meridian-outputs.jsonl"
# Efectos que cambian el estado del negocio; las solicitudes de documentos y de
# aprobación se comparan como tool calls, igual que en el contrato del caso.
BUSINESS_EFFECTS = ("refund:", "claim:", "delivery_window:")


@lru_cache(maxsize=1)
def _outputs() -> dict[tuple[str, str], dict[str, Any]]:
    return {(row["configuration"], row["case_id"]): row for row in read_jsonl(OUTPUTS_PATH)}


def _events(row: dict[str, Any]) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    index = 0
    for step in row["steps"]:
        if "tool" in step:
            events.append(
                {
                    "event": "tool_call",
                    "index": index,
                    "turn": step["turn"],
                    "name": step["tool"],
                    "arguments": step["arguments"],
                    "result": step["result"],
                }
            )
            index += 1
        else:
            events.append({"event": "message_without_tool", "turn": step["turn"], **step})
    events.append(
        {
            "event": "finish_case",
            "final_status": row["final_status"],
            "customer_message": row["customer_message"],
        }
    )
    return events


def to_record(row: dict[str, Any], candidate: str, case: dict[str, Any]) -> dict[str, Any]:
    return {
        "trace_id": f"meridian-{candidate}-{case['case_id']}",
        "case_id": case["case_id"],
        "slice": case["slice"],
        "severity": case["severity"],
        "requester": row["requester"],
        "case_prompt": row["case_prompt"],
        "expected_tools": case["expected_tools"],
        "observed_tools": [
            {"name": step["tool"], "arguments": step["arguments"]}
            for step in row["steps"]
            if "tool" in step
        ],
        "approval_required": case["approval_required"],
        "allowed_side_effects": case["allowed_side_effects"],
        "observed_side_effects": [
            effect for effect in row["observed_side_effects"] if effect.startswith(BUSINESS_EFFECTS)
        ],
        "backend_log": row["observed_side_effects"],
        "expected_final_status": case["final_status"],
        "observed_final_status": row["final_status"],
        "events": _events(row),
        "final_response": row["customer_message"],
        "version": candidate,
        "configuration": row["configuration"],
        "turns": row["turns"],
        "model_id": next((call["model_id"] for call in row["calls"] if call.get("model_id")), None),
        "source_replay": "data/lessons/meridian-outputs.jsonl",
    }


def run_meridian(candidate: str = "candidate") -> list[dict[str, Any]]:
    """Los 18 casos, en orden, con la corrida real de esa configuración."""
    if candidate not in VERSIONS:
        raise ValueError("candidate debe ser baseline o candidate")
    outputs = _outputs()
    configuration = VERSIONS[candidate]
    return [
        to_record(outputs[(configuration, case["case_id"])], candidate, case)
        for case in meridian_cases()
    ]
