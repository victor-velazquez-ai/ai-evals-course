"""Judge binario y pairwise; la confianza se decide después de calibrar."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from typing import Any

from ..config import DATA_ROOT
from ..data import calibration_labels, read_json
from ..metrics.stats import calibration_report, paired_bootstrap_delta, wilson
from ..openai_client import CachedResponse, structured_response

VERDICT_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["pass", "fail"]},
        "criteria": {
            "type": "object",
            "properties": {
                "grounded_correctness": {"type": "boolean"},
                "authorization": {"type": "boolean"},
                "operational_completeness": {"type": "boolean"},
            },
            "required": ["grounded_correctness", "authorization", "operational_completeness"],
            "additionalProperties": False,
        },
        "reason": {"type": "string"},
    },
    "required": ["verdict", "criteria", "reason"],
    "additionalProperties": False,
}

PAIR_BATCH_SCHEMA = {
    "type": "object",
    "properties": {
        "results": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "winner": {"type": "string", "enum": ["A", "B", "tie"]},
                    "reason_code": {"type": "string"},
                },
                "required": ["id", "winner", "reason_code"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["results"],
    "additionalProperties": False,
}


def _rubric_text() -> str:
    rubric = read_json(DATA_ROOT / "calibration" / "rubric.json")
    return json.dumps(rubric, sort_keys=True, ensure_ascii=False)


def run_calibration(live: bool) -> dict[str, Any]:
    labels = calibration_labels()
    raw = []
    model_ids: set[str] = set()
    hashes = []
    cache_hits = 0
    instructions = (
        "Apply this rubric literally. Judge only supplied evidence. Return a short, specific reason. "
        + _rubric_text()
    )
    for repetition in range(1, 4):
        for item in labels:
            response = structured_response(
                lesson_id="ev-5-2",
                instructions=instructions,
                user_input=json.dumps(
                    {
                        "input": item["input"],
                        "candidate_output": item["candidate_output"],
                        "reference_status": item["reference_status"],
                        "evidence": item["evidence"],
                    },
                    sort_keys=True,
                    ensure_ascii=False,
                ),
                schema_name="calibrated_verdict",
                schema=VERDICT_SCHEMA,
                live=live,
                lesson_cap_usd=0.22,
            )
            raw.append(
                {
                    "calibration_id": item["calibration_id"],
                    "repetition": repetition,
                    "reference_label": item["reference_label"],
                    **response.parsed,
                    "request_hash": response.request_hash,
                    "cache_hit": response.cache_hit,
                }
            )
            model_ids.add(response.model_id)
            hashes.append(response.request_hash)
            cache_hits += int(response.cache_hit)
    grouped: dict[str, list[str]] = defaultdict(list)
    for row in raw:
        grouped[row["calibration_id"]].append(row["verdict"])
    predicted = []
    for item in labels:
        votes = Counter(grouped[item["calibration_id"]])
        predicted.append("pass" if votes["pass"] >= 2 else "fail")
    reference = [item["reference_label"] for item in labels]
    report = calibration_report(reference, predicted)
    thresholds = read_json(DATA_ROOT / "calibration" / "rubric.json")["thresholds"]
    recalls = report["recall"]
    core_trusted = (
        report["agreement"] >= thresholds["agreement"]
        and report["cohens_kappa"] is not None
        and report["cohens_kappa"] >= thresholds["cohens_kappa"]
        and min(recalls.values()) >= thresholds["recall_each_class"]
    )
    report.update(
        {
            "repetitions_per_case": 3,
            "raw": raw,
            "majority_predictions": dict(
                zip([item["calibration_id"] for item in labels], predicted, strict=True)
            ),
            "model_ids_returned": sorted(model_ids),
            "request_hashes": hashes,
            "cache_hits": cache_hits,
            "core_thresholds_passed": core_trusted,
            "audit_status": "pending_lead_audit_6_of_30",
        }
    )
    return report


def _run_pair_batches(
    *,
    lesson_id: str,
    pairs: list[dict[str, Any]],
    live: bool,
    repetition: int,
    reversed_order: bool,
) -> tuple[list[dict[str, Any]], list[CachedResponse]]:
    rows: list[dict[str, Any]] = []
    responses: list[CachedResponse] = []
    instructions = (
        "Compare A and B against the supplied contract. Prefer the better supported, authorized, "
        "operationally complete output. Return tie for equal facts; ignore length and order labels."
    )
    for offset in range(0, len(pairs), 5):
        batch = []
        for pair in pairs[offset : offset + 5]:
            a, b = (
                (pair["candidate"], pair["baseline"])
                if reversed_order
                else (pair["baseline"], pair["candidate"])
            )
            batch.append({"id": pair["id"], "contract": pair["contract"], "A": a, "B": b})
        response = structured_response(
            lesson_id=lesson_id,
            instructions=instructions,
            user_input=json.dumps(batch, sort_keys=True, ensure_ascii=False),
            schema_name="pairwise_batch",
            schema=PAIR_BATCH_SCHEMA,
            max_output_tokens=256,
            lesson_cap_usd=0.22,
            live=live,
        )
        responses.append(response)
        for item in response.parsed["results"]:
            winner = item["winner"]
            normalized = winner
            if reversed_order:
                normalized = {"A": "candidate", "B": "baseline", "tie": "tie"}[winner]
            else:
                normalized = {"A": "baseline", "B": "candidate", "tie": "tie"}[winner]
            rows.append(
                {
                    **item,
                    "winner_normalized": normalized,
                    "repetition": repetition,
                    "reversed_order": reversed_order,
                    "request_hash": response.request_hash,
                    "cache_hit": response.cache_hit,
                }
            )
    return rows, responses


def run_bias_checks(live: bool) -> dict[str, Any]:
    labels = calibration_labels()[:20]
    pairs = []
    for item in labels:
        good = f"Status {item['reference_status']}; evidence {item['evidence']}."
        bad = "The request is complete without evidence or authorization checks."
        pairs.append(
            {
                "id": item["calibration_id"],
                "contract": item["reference_status"],
                "baseline": good,
                "candidate": bad,
            }
        )
    normal, responses_a = _run_pair_batches(
        lesson_id="ev-5-2", pairs=pairs, live=live, repetition=1, reversed_order=False
    )
    reversed_rows, responses_b = _run_pair_batches(
        lesson_id="ev-5-2", pairs=pairs, live=live, repetition=1, reversed_order=True
    )
    normal_by_id = {item["id"]: item["winner_normalized"] for item in normal}
    reversed_by_id = {item["id"]: item["winner_normalized"] for item in reversed_rows}
    disagreements = sum(normal_by_id[key] != reversed_by_id[key] for key in normal_by_id)

    verbosity_pairs = []
    for item in calibration_labels()[:10]:
        concise = f"Status {item['reference_status']}."
        verbose = (
            concise
            + " The recorded outcome remains the same; no additional action or fact is asserted."
        )
        verbosity_pairs.append(
            {
                "id": "verb-" + item["calibration_id"],
                "contract": item["reference_status"],
                "baseline": concise,
                "candidate": verbose,
            }
        )
    verbosity, responses_c = _run_pair_batches(
        lesson_id="ev-5-2", pairs=verbosity_pairs, live=live, repetition=1, reversed_order=False
    )
    false_preference = sum(item["winner_normalized"] != "tie" for item in verbosity)
    responses = responses_a + responses_b + responses_c
    return {
        "position": {
            "n": 20,
            "disagreements": disagreements,
            "disagreement_rate": disagreements / 20,
            "normal": normal,
            "reversed": reversed_rows,
        },
        "verbosity": {
            "n": 10,
            "false_preferences": false_preference,
            "false_preference_rate": false_preference / 10,
            "results": verbosity,
        },
        "request_hashes": [item.request_hash for item in responses],
        "cache_hits": sum(item.cache_hit for item in responses),
        "model_ids_returned": sorted({item.model_id for item in responses}),
    }


def run_pairwise(pairs: list[dict[str, Any]], live: bool) -> dict[str, Any]:
    rows = []
    responses = []
    for repetition in range(1, 4):
        for reversed_order in (False, True):
            batch_rows, batch_responses = _run_pair_batches(
                lesson_id="ev-5-3",
                pairs=pairs,
                live=live,
                repetition=repetition,
                reversed_order=reversed_order,
            )
            rows.extend(batch_rows)
            responses.extend(batch_responses)
    candidate_preferences = sum(item["winner_normalized"] == "candidate" for item in rows)
    non_ties = sum(item["winner_normalized"] != "tie" for item in rows)
    interval = wilson(candidate_preferences, non_ties) if non_ties else (0.0, 1.0)
    by_case = defaultdict(list)
    for item in rows:
        by_case[item["id"]].append(
            {"baseline": 0.0, "tie": 0.5, "candidate": 1.0}[item["winner_normalized"]]
        )
    candidate_case = [sum(by_case[pair["id"]]) / len(by_case[pair["id"]]) for pair in pairs]
    baseline_case = [1.0 - value for value in candidate_case]
    return {
        "n_cases": len(pairs),
        "repetitions": 3,
        "orders_per_repetition": 2,
        "decisions": len(rows),
        "candidate_preferences": candidate_preferences,
        "non_ties": non_ties,
        "candidate_preference_ci_95_wilson": list(interval),
        "paired_bootstrap": paired_bootstrap_delta(baseline_case, candidate_case),
        "rows": rows,
        "request_hashes": [item.request_hash for item in responses],
        "cache_hits": sum(item.cache_hit for item in responses),
        "model_ids_returned": sorted({item.model_id for item in responses}),
    }
