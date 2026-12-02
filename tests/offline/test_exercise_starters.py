from exercises.section_01.starter import summarize_distribution
from exercises.section_02.starter import group_evidence
from exercises.section_03.starter import missing_provenance
from exercises.section_04.starter import score_contract
from exercises.section_05.starter import majority_verdict
from exercises.section_06.starter import observed_cost
from exercises.section_07.starter import gate


def test_section_01_distribution_not_demo() -> None:
    result = summarize_distribution(True, [True, False, False, True])
    assert result["demo_passed"] is True
    assert result["suite_pass_rate"] == 0.5


def test_section_02_preserves_evidence() -> None:
    rows = [
        {"open_code": "approval_skipped", "evidence_id": "MDN-4101"},
        {"open_code": "approval_skipped", "evidence_id": "MDN-4109"},
    ]
    assert group_evidence(rows) == {"approval_skipped": ["MDN-4101", "MDN-4109"]}


def test_section_03_requires_provenance() -> None:
    assert missing_provenance({"source": "gold"}) == [
        "producer",
        "reference_label",
        "rubric_version",
    ]


def test_section_04_localizes_failure() -> None:
    result = score_contract({"status": "approved"}, {"status": "pending"})
    assert result["passed"] is False
    assert result["checks"][0]["reason_code"] == "status_mismatch"


def test_section_05_keeps_disagreement() -> None:
    result = majority_verdict(["pass", "fail", "pass"])
    assert result == {"verdict": "pass", "agreement": 2 / 3}


def test_section_06_uses_only_reconciled_calls() -> None:
    result = observed_cost(
        [
            {"status": "ok", "input_tokens": 5, "output_tokens": 2, "cost_usd": 0.001},
            {"status": "failed_before_usage", "cost_usd": 0},
        ]
    )
    assert result["completed_calls"] == 1
    assert result["cost_usd"] == 0.001


def test_section_07_blocks_weak_slice() -> None:
    result = gate(0.98, {"authorization": 0.8}, minimum=0.9)
    assert result["passed"] is False
    assert result["failed_slices"] == ["authorization"]
