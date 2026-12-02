from __future__ import annotations

import json
import re

from ai_evals_course.config import DATA_ROOT
from ai_evals_course.manifests import sha256_file

CAL = DATA_ROOT / "calibration"
CRITERIA = ("grounded_correctness", "authorization", "operational_completeness")


def _rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def test_v2_labels_match_frozen_hashes() -> None:
    frozen = (CAL / "FROZEN.md").read_text(encoding="utf-8")
    for name in (
        "labels.jsonl",
        "audit-sample.json",
        "rubric.json",
        "v2-selection.json",
        "v2-outputs.jsonl",
    ):
        match = re.search(rf"`{re.escape(name)}`: `([0-9a-f]{{64}})`", frozen)
        assert match, name
        assert sha256_file(CAL / name) == match.group(1), name


def test_v1_retired_unchanged() -> None:
    assert (
        sha256_file(CAL / "_v1" / "labels.jsonl")
        == "a3fb506f6eb496364675e46f0275f46c638ec98634255ce034f90bc999d1b0cf"
    )
    assert "RETIRADA" in (CAL / "FROZEN.md").read_text(encoding="utf-8")


def test_v2_rows_are_real_outputs_with_model_assisted_labels() -> None:
    labels = _rows(CAL / "labels.jsonl")
    selection = json.loads((CAL / "v2-selection.json").read_text(encoding="utf-8"))
    outputs = {row["output_id"]: row for row in _rows(CAL / "v2-outputs.jsonl")}
    assert [row["calibration_id"] for row in labels] == selection["calibration_ids"]
    assert 30 <= len(labels) <= 40
    for row in labels:
        assert row["source_output_id"] in outputs
        assert row["producer"] == "lead team (Claude Code) with rubric"
        assert row["model_assisted"] is True and row["human_label"] is False
        assert set(row["criteria_labels"]) == set(CRITERIA)
        assert all(row["rationale"][name].strip() for name in CRITERIA)
        expected = "pass" if all(v == "pass" for v in row["criteria_labels"].values()) else "fail"
        assert row["reference_label"] == expected
        assert "missing:chunk" not in row["candidate_output"]
    passes = sum(row["reference_label"] == "pass" for row in labels)
    assert 0.3 <= passes / len(labels) <= 0.7


def test_audit_sample_and_result_are_consistent() -> None:
    labels = {row["calibration_id"]: row for row in _rows(CAL / "labels.jsonl")}
    sample = json.loads((CAL / "audit-sample.json").read_text(encoding="utf-8"))
    assert sample["n"] == 6 and sample["selected_before_judge"] is True
    assert set(sample["ids"]) <= set(labels)
    result = json.loads((CAL / "audit-result.json").read_text(encoding="utf-8"))
    assert result["human_audit"] is False
    assert result["judge_results_existed_at_audit_time"] is False
    assert result["sample_ids"] == sample["ids"]
    agreements = sum(item["verdict_agrees"] for item in result["items"])
    assert agreements == result["verdict_agreements"]
