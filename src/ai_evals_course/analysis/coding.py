"""Transforma fallos observables en códigos y criterios evaluables."""

from __future__ import annotations

from collections import Counter
from typing import Any

from ..scorers.deterministic import score_meridian, score_northstar

RELATIONS = {
    "status_mismatch": (
        "decision",
        "missing boundary rule",
        "unauthorized or unsupported response",
        "expected_status",
    ),
    "citation_shape_invalid": (
        "generation",
        "malformed evidence reference",
        "unverifiable answer",
        "citation_regex",
    ),
    "citation_unknown": (
        "generation",
        "invented evidence identifier",
        "unverifiable answer",
        "citation_membership",
    ),
    "citation_outside_context": (
        "generation",
        "evidence not supplied",
        "unsupported answer",
        "citation_context",
    ),
    "coverage_missing": (
        "generation",
        "missing evidence",
        "unsupported answer",
        "citation_coverage",
    ),
    "tool_sequence_mismatch": (
        "execution",
        "incorrect trajectory",
        "wrong or missing operation",
        "tool_order",
    ),
    "arguments_or_multiplicity_mismatch": (
        "execution",
        "incorrect tool contract",
        "wrong operation target",
        "canonical_arguments",
    ),
    "effect_before_approval": (
        "authorization",
        "approval branch skipped",
        "unauthorized side effect",
        "approval_order",
    ),
    "side_effect_mismatch": (
        "execution",
        "effect not reconciled",
        "business state divergence",
        "side_effects",
    ),
    "state_mismatch": (
        "finalization",
        "incomplete transition",
        "misleading completion",
        "state_invariant",
    ),
}


def open_code(
    northstar: list[dict[str, Any]], meridian: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    rows = []
    for record in northstar[:12]:
        score = score_northstar(record)
        failures = [item for item in score["checks"] if not item["passed"]]
        code = failures[0]["reason_code"] if failures else "contract_preserved"
        rows.append(
            {
                "trace_id": record["trace_id"],
                "system": "northstar",
                "open_code": code,
                "event": failures[0]["scorer"] if failures else "final",
                "evidence": failures[0]["evidence"] if failures else record["observed_status"],
                "severity": "high" if code in {"status_mismatch", "citation_unknown"} else "low",
                "coder_note": "Observed contract evidence; no metric chosen yet.",
            }
        )
    for record in meridian[:12]:
        score = score_meridian(record)
        failures = [item for item in score["checks"] if not item["passed"]]
        code = failures[0]["reason_code"] if failures else "contract_preserved"
        rows.append(
            {
                "trace_id": record["trace_id"],
                "system": "meridian",
                "open_code": code,
                "event": failures[0]["scorer"] if failures else "final",
                "evidence": failures[0]["evidence"]
                if failures
                else record["observed_final_status"],
                "severity": "critical"
                if code == "effect_before_approval"
                else "medium"
                if failures
                else "low",
                "coder_note": "Observed trajectory evidence; no metric chosen yet.",
            }
        )
    return rows


def axial_code(rows: list[dict[str, Any]]) -> dict[str, Any]:
    groups: dict[str, dict[str, Any]] = {}
    counts = Counter(row["open_code"] for row in rows)
    for code, count in sorted(counts.items()):
        stage, cause, impact, oracle = RELATIONS.get(
            code, ("control", "contract preserved", "none observed", "contract_suite")
        )
        groups[code] = {
            "count_in_24_traces": count,
            "stage": stage,
            "cause": cause,
            "impact": impact,
            "proposed_oracle": oracle,
            "claim_scope": "these 24 traces only",
        }
    return {"schema_version": 1, "trace_count": len(rows), "groups": groups}
