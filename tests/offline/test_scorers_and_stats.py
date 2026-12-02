from __future__ import annotations

import math

from ai_evals_course.adapters.meridian import run_meridian
from ai_evals_course.adapters.northstar import replay_northstar
from ai_evals_course.metrics.stats import calibration_report, paired_bootstrap_delta, wilson
from ai_evals_course.scorers.deterministic import aggregate, score_meridian, score_northstar


def test_citation_checks_localize_a_fabricated_identifier() -> None:
    northstar = dict(next(row for row in replay_northstar("v2") if row["query_id"] == "q03"))
    northstar["citation_ids"] = ["northstar-health:NSH-IT-520:2026.1:deadbeefdead:9999"]
    nscore = score_northstar(northstar)
    assert "citation_unknown" in {item["reason_code"] for item in nscore["checks"]}


def test_approval_check_localizes_an_effect_before_approval() -> None:
    meridian = dict(run_meridian("baseline")[0])
    tools = list(meridian["observed_tools"])
    meridian["observed_tools"] = [tools[0], tools[1], tools[3], tools[2]]
    mscore = score_meridian(meridian)
    assert "effect_before_approval" in {item["reason_code"] for item in mscore["checks"]}


def test_deterministic_suite_has_mixed_results() -> None:
    northstar = aggregate([score_northstar(row) for row in replay_northstar("v2")])
    meridian = aggregate([score_meridian(row) for row in run_meridian("candidate")])
    assert 0 < northstar["failed"] < northstar["n"]
    assert 0 < meridian["failed"] < meridian["n"]


def test_calibration_formulas() -> None:
    reference = ["pass", "pass", "fail", "fail"]
    predicted = ["pass", "fail", "fail", "fail"]
    report = calibration_report(reference, predicted)
    assert report["agreement"] == 0.75
    assert math.isclose(report["cohens_kappa"], 0.5)
    assert report["recall"] == {"pass": 0.5, "fail": 1.0}


def test_wilson_and_paired_bootstrap() -> None:
    low, high = wilson(8, 10)
    assert 0.49 < low < 0.50
    assert 0.94 < high < 0.95
    result = paired_bootstrap_delta([0, 0, 1, 1], [1, 0, 1, 1], repetitions=1000)
    assert result["delta"] == 0.25
    assert result["n"] == 4
