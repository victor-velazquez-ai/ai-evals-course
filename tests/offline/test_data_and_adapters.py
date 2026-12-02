from __future__ import annotations

import json
from pathlib import Path

from ai_evals_course.adapters.meridian import run_meridian
from ai_evals_course.adapters.northstar import replay_northstar
from ai_evals_course.config import DATA_ROOT
from ai_evals_course.manifests import sha256_file


def test_northstar_frozen_contract() -> None:
    rows = [
        json.loads(line)
        for line in (DATA_ROOT / "northstar/golden.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(rows) == 50
    assert sum(row["expected_status"] == "answered" for row in rows) == 38
    assert (
        sha256_file(DATA_ROOT / "northstar/golden.jsonl")
        == "c773b5e11da2fb1de2728111eb07dd723f1ead3d1b2f4b3d935b91b120630bed"
    )


def test_provenance_recalculates_destination_hashes() -> None:
    report = json.loads((DATA_ROOT / "provenance.json").read_text(encoding="utf-8"))
    root = DATA_ROOT.parent
    for item in report["files"]:
        assert sha256_file(root / item["destination_path"]) == item["destination_sha256"]


def test_two_northstar_versions_are_50_real_outputs() -> None:
    first = replay_northstar("v1")
    second = replay_northstar("v2")
    assert len(first) == len(second) == 50
    assert {row["configuration"] for row in first} == {"ns-dense-top1-norouter"}
    assert {row["configuration"] for row in second} == {"ns-capstone"}
    assert first[0]["trace_id"] != second[0]["trace_id"]
    # v1 no tiene router: el generador siempre se llama.
    assert all(row["generator_called"] for row in first)
    # Ninguna respuesta es la primera oración de un chunk (plantilla de la ronda 1).
    assert all(
        "deadbeefdead" not in value for row in first + second for value in row["citation_ids"]
    )


def test_meridian_real_agent_runs_all_cases() -> None:
    rows = run_meridian("candidate")
    assert len(rows) == 18
    assert {row["configuration"] for row in rows} == {"md-guarded"}
    assert all(row["events"][-1]["event"] == "finish_case" for row in rows)
    assert all(item["name"] != "finish_case" for row in rows for item in row["observed_tools"])
    assert any(row["approval_required"] for row in rows)


def test_lesson_outputs_match_frozen_hashes() -> None:
    frozen = (DATA_ROOT / "lessons" / "FROZEN.md").read_text(encoding="utf-8")
    for name in ("lesson-plan.json", "northstar-outputs.jsonl", "meridian-outputs.jsonl"):
        assert sha256_file(DATA_ROOT / "lessons" / name) in frozen


def test_freeze_files_exist() -> None:
    for name in ("northstar", "meridian", "calibration", "synthetic", "lessons"):
        assert Path(DATA_ROOT / name / "FROZEN.md").exists()
