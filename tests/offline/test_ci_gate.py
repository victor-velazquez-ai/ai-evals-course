"""Gate predeclarado: crítico sin regresión y agregado Meridian >= 90 %."""

from __future__ import annotations

import os

import pytest

from ai_evals_course.gate import gate_report


@pytest.mark.gate
def test_candidate_gate() -> None:
    report = gate_report(os.getenv("EV_CANDIDATE", "fixed"))
    assert not report["problems"], "; ".join(report["problems"])


def test_gate_blocks_the_regressive_fixture() -> None:
    """Salud del gate: si no bloquea la versión regresiva conocida, el gate está roto."""
    report = gate_report("regressive")
    assert report["blocked"]
    assert report["critical_failures"] or report["pass_rate"] < 0.90
