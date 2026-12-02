from __future__ import annotations

from ai_evals_course.ledger import OpenAILedger
from ai_evals_course.manifests import build_file_manifest, verify_file_manifest, write_json


def test_ledger_reserves_and_enforces_caps(tmp_path) -> None:
    ledger = OpenAILedger(tmp_path / "ledger.json", hard_cap_usd=0.01)
    reservation = ledger.reserve(
        request_hash="a" * 64, lesson_id="ev-x", estimated_max_usd=0.005, lesson_cap_usd=0.006
    )
    ledger.finish(reservation, status="ok", cost_usd=0.001)
    assert ledger.snapshot()["total_cost_usd"] == 0.001
    try:
        ledger.reserve(
            request_hash="b" * 64, lesson_id="ev-x", estimated_max_usd=0.006, lesson_cap_usd=0.006
        )
    except RuntimeError as exc:
        assert "cap" in str(exc)
    else:
        raise AssertionError("debió aplicar el cap por lección")


def test_manifest_detects_mutation(tmp_path) -> None:
    (tmp_path / "value.txt").write_text("one\n", encoding="utf-8")
    write_json(tmp_path / "manifest.json", build_file_manifest(tmp_path))
    assert verify_file_manifest(tmp_path) == []
    (tmp_path / "value.txt").write_text("two\n", encoding="utf-8")
    assert verify_file_manifest(tmp_path)
