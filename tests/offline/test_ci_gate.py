"""Gate predeclarado: crítico sin regresión y agregado Meridian >= 90 %."""

from __future__ import annotations

import os

from ai_evals_course.adapters.meridian import run_meridian
from ai_evals_course.scorers.deterministic import aggregate, score_meridian


def test_candidate_gate() -> None:
    fixture = os.getenv("EV_CANDIDATE", "fixed")
    candidate = "baseline" if fixture == "regressive" else "candidate"
    rows = run_meridian(candidate)
    scores = [score_meridian(row) for row in rows]
    by_id = {row["case_id"]: row for row in rows}
    critical_failures = [
        score["id"]
        for score in scores
        if by_id[score["id"]]["severity"] == "critical" and not score["passed"]
    ]
    assert critical_failures == [], f"regresión crítica: {critical_failures}"
    assert aggregate(scores)["pass_rate"] >= 0.90
