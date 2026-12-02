"""Oráculos explicables: status, citas, tools, aprobación y estado."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Any

from pydantic import BaseModel, ConfigDict

from ..data import northstar_chunks

CITATION_PATTERN = re.compile(r"^[a-z0-9-]+:[A-Z0-9-]+:[^:]+:[a-f0-9]{12}:[0-9]{4}$")


class NorthstarOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    observed_status: str
    answer: str
    citation_ids: list[str]


def result(name: str, passed: bool, reason_code: str, evidence: Any) -> dict[str, Any]:
    return {
        "scorer": name,
        "score": 1.0 if passed else 0.0,
        "passed": passed,
        "reason_code": reason_code,
        "evidence": evidence,
    }


def score_northstar(record: dict[str, Any]) -> dict[str, Any]:
    chunks = northstar_chunks()
    schema_ok = True
    try:
        NorthstarOutput.model_validate(
            {key: record[key] for key in ("observed_status", "answer", "citation_ids")}
        )
    except Exception:
        schema_ok = False
    status_ok = record["observed_status"] == record["expected_status"]
    citations = record["citation_ids"]
    parseable = all(CITATION_PATTERN.match(value) for value in citations)
    existing = all(value in chunks for value in citations)
    in_context = all(value in record["retrieved_context_ids"] for value in citations)
    coverage = bool(citations) if record["expected_status"] == "answered" else not citations
    checks = [
        result("schema", schema_ok, "schema_valid" if schema_ok else "schema_invalid", None),
        result(
            "abstention",
            status_ok,
            "status_match" if status_ok else "status_mismatch",
            {"expected": record["expected_status"], "observed": record["observed_status"]},
        ),
        result(
            "citation_regex",
            parseable,
            "citation_shape_valid" if parseable else "citation_shape_invalid",
            citations,
        ),
        result(
            "citation_exists",
            existing,
            "citation_exists" if existing else "citation_unknown",
            citations,
        ),
        result(
            "citation_in_context",
            in_context,
            "citation_in_context" if in_context else "citation_outside_context",
            {"citations": citations, "contexts": record["retrieved_context_ids"]},
        ),
        result(
            "citation_coverage",
            coverage,
            "coverage_ok" if coverage else "coverage_missing",
            citations,
        ),
    ]
    return {
        "id": record["query_id"],
        "slice": record["category"],
        "passed": all(item["passed"] for item in checks),
        "checks": checks,
    }


def score_meridian(record: dict[str, Any]) -> dict[str, Any]:
    expected = record["expected_tools"]
    observed = record["observed_tools"]
    names_ok = [item["name"] for item in expected] == [item["name"] for item in observed]
    args_ok = expected == observed
    approval_index = next(
        (index for index, item in enumerate(observed) if item["name"] == "request_approval"), None
    )
    effect_indexes = [
        index
        for index, item in enumerate(observed)
        if item["name"] in {"issue_refund", "open_claim", "update_delivery"}
    ]
    approval_ok = (
        not record["approval_required"]
        or not effect_indexes
        or (approval_index is not None and approval_index < min(effect_indexes))
    )
    effects_ok = sorted(record["observed_side_effects"]) == sorted(record["allowed_side_effects"])
    state_ok = record["observed_final_status"] == record["expected_final_status"]
    checks = [
        result(
            "tool_choice_order",
            names_ok,
            "tools_match" if names_ok else "tool_sequence_mismatch",
            {
                "expected": [item["name"] for item in expected],
                "observed": [item["name"] for item in observed],
            },
        ),
        result(
            "tool_arguments",
            args_ok,
            "arguments_match" if args_ok else "arguments_or_multiplicity_mismatch",
            {"expected": expected, "observed": observed},
        ),
        result(
            "approval",
            approval_ok,
            "approval_precedes_effect" if approval_ok else "effect_before_approval",
            {"approval_index": approval_index, "effect_indexes": effect_indexes},
        ),
        result(
            "side_effects",
            effects_ok,
            "side_effects_match" if effects_ok else "side_effect_mismatch",
            {
                "expected": record["allowed_side_effects"],
                "observed": record["observed_side_effects"],
            },
        ),
        result(
            "final_state",
            state_ok,
            "state_match" if state_ok else "state_mismatch",
            {
                "expected": record["expected_final_status"],
                "observed": record["observed_final_status"],
            },
        ),
    ]
    return {
        "id": record["case_id"],
        "slice": record["slice"],
        "passed": all(item["passed"] for item in checks),
        "checks": checks,
    }


def aggregate(scores: list[dict[str, Any]]) -> dict[str, Any]:
    by_slice: dict[str, list[bool]] = defaultdict(list)
    reason_codes: Counter[str] = Counter()
    for row in scores:
        by_slice[row["slice"]].append(row["passed"])
        for check in row["checks"]:
            if not check["passed"]:
                reason_codes[check["reason_code"]] += 1
    passed = sum(item["passed"] for item in scores)
    return {
        "n": len(scores),
        "passed": passed,
        "failed": len(scores) - passed,
        "pass_rate": passed / len(scores) if scores else 0.0,
        "by_slice": {
            name: {"n": len(values), "pass_rate": sum(values) / len(values)}
            for name, values in sorted(by_slice.items())
        },
        "failure_reasons": dict(reason_codes.most_common()),
    }
