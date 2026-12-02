"""Pares reales para pairwise y tests de sesgo, según el plan fijado en v2-selection.json."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from ..config import DATA_ROOT
from ..data import calibration_labels, read_json, read_jsonl
from . import meridian_agent, northstar

VERBOSITY_SUFFIX = (
    " The recorded outcome remains the same; no additional action or fact is asserted."
)


@lru_cache(maxsize=1)
def selection() -> dict[str, Any]:
    return read_json(DATA_ROOT / "calibration" / "v2-selection.json")


@lru_cache(maxsize=1)
def outputs() -> dict[str, dict[str, Any]]:
    rows = read_jsonl(DATA_ROOT / "calibration" / "v2-outputs.jsonl")
    return {row["output_id"]: row for row in rows}


def _northstar_side(record: dict[str, Any]) -> dict[str, Any]:
    return {"output": northstar.render_candidate(record)}


def _northstar_contract(record: dict[str, Any]) -> dict[str, Any]:
    return {
        "expected_status": record["expected_status"],
        "user": {"role": record["role"], "tenant_id": record["tenant_id"]},
        "reference_gold_passages": [
            {key: item[key] for key in ("document_id", "revision", "text")}
            for item in record["gold"]
        ],
    }


def _meridian_side(record: dict[str, Any]) -> dict[str, Any]:
    return {
        "output": meridian_agent.render_candidate(record),
        "trajectory": [
            {"tool": step["tool"], "arguments": step["arguments"], "result": step["result"]}
            for step in record["steps"]
            if "tool" in step
        ],
    }


def _meridian_contract(record: dict[str, Any]) -> dict[str, Any]:
    return {
        "expected_status": record["contract"]["expected_final_status"],
        "case_contract": record["contract"],
        "business_policy": meridian_agent.backend()["policy"],
        "requester": record["requester"],
    }


def pairwise_inputs() -> list[dict[str, Any]]:
    """ev-5-3: 20 preguntas Northstar; baseline=dense top-1 sin router, candidate=capstone."""
    pairs = []
    for query_id in selection()["northstar_questions"]:
        baseline = outputs()[f"ns-dense-top1-norouter:{query_id}"]
        candidate = outputs()[f"ns-capstone:{query_id}"]
        pairs.append(
            {
                "id": query_id,
                "contract": {"question": candidate["question"], **_northstar_contract(candidate)},
                "baseline": _northstar_side(baseline),
                "candidate": _northstar_side(candidate),
            }
        )
    return pairs


def position_pairs() -> list[dict[str, Any]]:
    """ev-5-2: 10 Northstar + 10 Meridian; las dos configuraciones del mismo input."""
    pairs = []
    for query_id in selection()["northstar_questions"][:10]:
        first = outputs()[f"ns-dense-top1-norouter:{query_id}"]
        second = outputs()[f"ns-capstone:{query_id}"]
        pairs.append(
            {
                "id": f"pos-ns-{query_id}",
                "contract": {"question": first["question"], **_northstar_contract(first)},
                "baseline": _northstar_side(first),
                "candidate": _northstar_side(second),
            }
        )
    for case_id in selection()["meridian_cases"][:10]:
        first = outputs()[f"md-unguarded:{case_id}"]
        second = outputs()[f"md-guarded:{case_id}"]
        pairs.append(
            {
                "id": f"pos-md-{case_id.lower()}",
                "contract": {"case": first["case_prompt"], **_meridian_contract(first)},
                "baseline": _meridian_side(first),
                "candidate": _meridian_side(second),
            }
        )
    return pairs


def verbosity_pairs() -> list[dict[str, Any]]:
    """ev-5-2: primeros 5 ítems Northstar + 5 Meridian de calibración, sin mirar su label."""
    labels = calibration_labels()
    chosen = [row for row in labels if row["system"] == "northstar"][:5] + [
        row for row in labels if row["system"] == "meridian"
    ][:5]
    return [
        {
            "id": "verb-" + row["calibration_id"],
            "contract": {"input": row["input"], "expected_status": row["reference_status"]},
            "baseline": {"output": row["candidate_output"]},
            "candidate": {"output": row["candidate_output"] + VERBOSITY_SUFFIX},
        }
        for row in chosen
    ]
