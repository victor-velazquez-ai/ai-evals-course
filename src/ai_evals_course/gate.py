"""Gate predeclarado de CI: ningún caso crítico fallido y pass rate Meridian >= 0.90.

Las dos reglas se fijaron en la ronda 1, antes de medir outputs reales, y no se
movieron después de ver resultados.
"""

from __future__ import annotations

from typing import Any

from .adapters.meridian import run_meridian
from .scorers.deterministic import aggregate, score_meridian

MINIMUM_PASS_RATE = 0.90
FIXTURES = {"regressive": "baseline", "fixed": "candidate"}


def gate_report(fixture: str) -> dict[str, Any]:
    candidate = FIXTURES[fixture]
    rows = run_meridian(candidate)
    scores = [score_meridian(row) for row in rows]
    by_id = {row["case_id"]: row for row in rows}
    critical_failures = [
        score["id"]
        for score in scores
        if by_id[score["id"]]["severity"] == "critical" and not score["passed"]
    ]
    summary = aggregate(scores)
    problems = []
    if critical_failures:
        problems.append(f"regresión crítica: {critical_failures}")
    if summary["pass_rate"] < MINIMUM_PASS_RATE:
        problems.append(f"pass rate Meridian {summary['pass_rate']:.3f} < {MINIMUM_PASS_RATE:.2f}")
    return {
        "fixture": fixture,
        "configuration": rows[0]["configuration"],
        "passed": summary["passed"],
        "n": summary["n"],
        "pass_rate": summary["pass_rate"],
        "critical_failures": critical_failures,
        "problems": problems,
        "blocked": bool(problems),
    }
