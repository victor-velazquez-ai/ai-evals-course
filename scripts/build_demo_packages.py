"""Compone los cinco paquetes editoriales desde capturas ya verificadas."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ai_evals_course.capture import write_capture_package  # noqa: E402
from ai_evals_course.manifests import sha256_file  # noqa: E402

CAPTURES = ROOT / "artifacts" / "captures"
CACHE = ROOT / "artifacts" / "cache" / "openai"


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def source_hashes(*lesson_ids: str) -> dict[str, str]:
    return {
        lesson_id: read_json(CAPTURES / lesson_id / "manifest.json")["package_sha256"]
        for lesson_id in lesson_ids
    }


def lesson_calls(*lesson_ids: str) -> list[dict[str, Any]]:
    ledger = read_json(ROOT / "artifacts" / "ledger" / "openai-ledger.json")
    selected = set(lesson_ids)
    return [item for item in ledger["calls"] if item.get("lesson_id") in selected]


def cache_artifacts(calls: list[dict[str, Any]]) -> tuple[dict[str, Path], list[dict[str, Any]]]:
    artifacts: dict[str, Path] = {}
    index = []
    for call in calls:
        request_hash = call["request_hash"]
        prefix = "embedding-" if call.get("model_id") == "text-embedding-3-small" else ""
        source = CACHE / f"{prefix}{request_hash}.json"
        if not source.exists():
            continue
        relative = f"request-cache/{source.name}"
        artifacts[relative] = source
        index.append(
            {
                "lesson_id": call["lesson_id"],
                "model_id": call.get("model_id"),
                "path": relative,
                "request_hash": request_hash,
                "sha256": sha256_file(source),
            }
        )
    unique_index = {item["path"]: item for item in index}
    return artifacts, [unique_index[key] for key in sorted(unique_index)]


def build_d1() -> None:
    sources = ("ev-1-2", "ev-2-1", "ev-2-2")
    report = {"source_capture_hashes": source_hashes(*sources), "trace_count": 24}
    taxonomy = read_json(CAPTURES / "ev-2-2" / "axial-taxonomy.json")
    write_capture_package(
        "ev-d1-error-analysis",
        command="uv run --frozen python scripts/build_demo_packages.py",
        stdout="D1 · OFFLINE · 24 trazas, códigos abiertos y taxonomía axial.\n",
        provider="none",
        key_values={"traces": 24, "systems": 2, "axial_groups": len(taxonomy["groups"])},
        artifacts={
            "northstar-traces.json": CAPTURES / "ev-1-2" / "northstar-traces.json",
            "meridian-traces.json": CAPTURES / "ev-1-2" / "meridian-traces.json",
            "trace-contract.json": CAPTURES / "ev-1-2" / "trace-contract.json",
            "open-codes.json": CAPTURES / "ev-2-1" / "open-codes.json",
            "axial-taxonomy.json": CAPTURES / "ev-2-2" / "axial-taxonomy.json",
            "package-report.json": report,
        },
        run_extra={"capture_mode": "offline", "redaction_status": "passed", **report},
    )


def build_d2() -> None:
    sources = ("ev-4-1", "ev-4-2", "ev-6-3")
    report = {"source_capture_hashes": source_hashes(*sources), "case_count": 68}
    failed = json.loads((CAPTURES / "ev-4-2" / "failed-evidence.json").read_text(encoding="utf-8"))
    write_capture_package(
        "ev-d2-deterministic",
        command="uv run --frozen python scripts/build_demo_packages.py",
        stdout="D2 · OFFLINE · 50 casos Northstar y 18 Meridian con evidencia por check.\n",
        provider="none",
        key_values={"northstar_cases": 50, "meridian_cases": 18, "failed_cases": len(failed)},
        artifacts={
            "deterministic-report.json": CAPTURES / "ev-4-1" / "deterministic-report.json",
            "failed-evidence.json": CAPTURES / "ev-4-2" / "failed-evidence.json",
            "ev-6-3-trajectory.json": CAPTURES / "ev-6-3" / "trajectory.json",
            "ev-6-3-trajectory-score.json": CAPTURES / "ev-6-3" / "trajectory-score.json",
            "ev-6-3-oracle-check.json": CAPTURES / "ev-6-3" / "oracle-check.json",
            "package-report.json": report,
        },
        run_extra={"capture_mode": "offline", "redaction_status": "passed", **report},
    )


def build_d3() -> None:
    sources = ("ev-5-1", "ev-5-2", "ev-5-3")
    calibration = read_json(CAPTURES / "ev-5-2" / "calibration-report.json")
    bias = read_json(CAPTURES / "ev-5-2" / "bias-report.json")
    pairwise = read_json(CAPTURES / "ev-5-3" / "pairwise-report.json")
    current = set(
        calibration["request_hashes"] + bias["request_hashes"] + pairwise["request_hashes"]
    )
    all_calls = lesson_calls("ev-5-2", "ev-5-3")
    calls = [item for item in all_calls if item["request_hash"] in current]
    retired = [item for item in all_calls if item["request_hash"] not in current]
    labels_path = ROOT / "data" / "calibration" / "labels.jsonl"
    first_label = json.loads(labels_path.read_text(encoding="utf-8").splitlines()[0])
    from datetime import datetime

    freeze_unix = datetime.fromisoformat(first_label["labeled_utc"]).timestamp()
    retired_v1 = [item for item in retired if item.get("completed_unix", 0) < freeze_unix]
    superseded_v2 = [item for item in retired if item.get("completed_unix", 0) >= freeze_unix]
    build_calls = lesson_calls("ev-cal-v2-build")
    cached, cache_index = cache_artifacts(calls)
    audit = calibration["audit"]
    report = {
        "source_capture_hashes": source_hashes(*sources),
        "calibration_set": calibration.get("calibration_set"),
        "observed_cost_usd": round(sum(float(item.get("cost_usd", 0)) for item in calls), 10),
        "ledger_calls": len(calls),
        "unique_cached_responses": len(cache_index),
        "retired_v1_judge_calls": len(retired_v1),
        "retired_v1_judge_cost_usd": round(
            sum(float(i.get("cost_usd", 0)) for i in retired_v1), 10
        ),
        "superseded_v2_pair_calls_256_tokens": len(superseded_v2),
        "superseded_v2_pair_calls_truncated": sum(
            i.get("status") == "invalid_or_truncated_json" for i in superseded_v2
        ),
        "superseded_v2_cost_usd": round(
            sum(float(i.get("cost_usd", 0)) for i in superseded_v2), 10
        ),
        "v2_output_generation_calls": len(build_calls),
        "v2_output_generation_cost_usd": round(
            sum(float(i.get("cost_usd", 0)) for i in build_calls), 10
        ),
        "audit_status": audit["status"],
    }
    calibration_dir = ROOT / "data" / "calibration"
    artifacts: dict[str, Any] = {
        "rubric.json": calibration_dir / "rubric.json",
        "labels.jsonl": calibration_dir / "labels.jsonl",
        "FROZEN.md": calibration_dir / "FROZEN.md",
        "v2-selection.json": calibration_dir / "v2-selection.json",
        "v2-outputs.jsonl": calibration_dir / "v2-outputs.jsonl",
        "v2-reference-labels.json": calibration_dir / "v2-reference-labels.json",
        "audit-sample.json": calibration_dir / "audit-sample.json",
        "calibration-report.json": CAPTURES / "ev-5-2" / "calibration-report.json",
        "bias-report.json": CAPTURES / "ev-5-2" / "bias-report.json",
        "pairwise-report.json": CAPTURES / "ev-5-3" / "pairwise-report.json",
        "ledger-calls.json": calls,
        "request-cache-index.json": cache_index,
        "package-report.json": report,
        **cached,
    }
    if (calibration_dir / "audit-result.json").exists():
        artifacts["audit-result.json"] = calibration_dir / "audit-result.json"
    write_capture_package(
        "ev-d3-judge",
        command="uv run --frozen python scripts/build_demo_packages.py",
        stdout="D3 · REPLAY · calibración v2 (outputs reales), bias y pairwise desde caché por request hash.\n",
        provider="openai",
        model_id="gpt-6-luna",
        key_values={
            "calibration_n": calibration["n"],
            "agreement": calibration["agreement"],
            "cohens_kappa": calibration["cohens_kappa"],
            "pairwise_n": pairwise["n_cases"],
            "observed_cost_usd": report["observed_cost_usd"],
            "audit_status": report["audit_status"],
        },
        artifacts=artifacts,
        run_extra={"capture_mode": "replay", "redaction_status": "passed", **report},
    )


def build_d4() -> None:
    sources = ("ev-6-1", "ev-6-2")
    ragas = read_json(CAPTURES / "ev-6-1" / "ragas-results.json")
    current = set(ragas["request_hashes"]) | set(ragas.get("embedding_request_hashes", []))
    all_calls = lesson_calls("ev-6-1")
    calls = [item for item in all_calls if item["request_hash"] in current]
    cached, cache_index = cache_artifacts(calls)
    observed = ragas["cost_usd"]
    earlier = [item for item in all_calls if item not in calls]
    report = {
        "source_capture_hashes": source_hashes(*sources),
        "observed_cost_usd": observed,
        "unique_requests": ragas.get("unique_requests"),
        "unique_cached_responses": len(cache_index),
        "earlier_ragas_run_calls": len(earlier),
        "earlier_ragas_run_cost_usd": round(
            sum(float(item.get("cost_usd", 0)) for item in earlier), 10
        ),
        "earlier_run_note": (
            "Ronda 1 evaluó respuestas de plantilla; sus llamadas siguen en el ledger "
            "(incluida una truncada no reconciliada) y no se narran."
        ),
    }
    artifacts: dict[str, Any] = {
        "ragas-inputs.json": CAPTURES / "ev-6-1" / "ragas-inputs.json",
        "ragas-results.json": CAPTURES / "ev-6-1" / "ragas-results.json",
        "deepeval-results.json": CAPTURES / "ev-6-2" / "deepeval-results.json",
        "ledger.json": ROOT / "artifacts" / "ledger" / "openai-ledger.json",
        "request-cache-index.json": cache_index,
        "package-report.json": report,
        **cached,
    }
    write_capture_package(
        "ev-d4-frameworks",
        command="uv run --frozen python scripts/build_demo_packages.py",
        stdout="D4 · REPLAY · RAGAS 0.4.4 y DeepEval 4.3.7 con costo observado.\n",
        provider="openai",
        model_id="gpt-6-luna",
        key_values={
            "ragas_cases": 8,
            "ragas_metrics": 4,
            "deepeval_cases": 3,
            "observed_cost_usd": observed,
        },
        artifacts=artifacts,
        run_extra={"capture_mode": "replay", "redaction_status": "passed", **report},
    )


def build_d5() -> None:
    sources = ("ev-7-1", "ev-7-2")
    screenshot_sources = sorted(
        path
        for vendor in ("langfuse", "langsmith")
        for path in (CAPTURES / "ev-7-1").glob(f"{vendor}-*.png")
    )
    screenshot_status = {
        "status": "complete" if len(screenshot_sources) >= 2 else "pending_external_edge_run",
        "required": "at least one real UI screenshot per vendor",
        "found": [path.name for path in screenshot_sources],
    }
    artifacts: dict[str, Any] = {
        "vendor-export.json": CAPTURES / "ev-7-1" / "vendor-export.json",
        "ui-screenshot-commands.json": CAPTURES / "ev-7-1" / "ui-screenshot-commands.json",
        "screenshot-status.json": screenshot_status,
        "ci-regressive.json": CAPTURES / "ev-7-2" / "ci-regressive.json",
        "ci-fixed.json": CAPTURES / "ev-7-2" / "ci-fixed.json",
        "workflow.yml": CAPTURES / "ev-7-2" / "workflow.yml",
    }
    for source in screenshot_sources:
        artifacts[f"screenshots/{source.name}"] = source
        metadata = source.with_name(source.stem + ".cdp.json")
        if metadata.exists():
            artifacts[f"screenshots/{metadata.name}"] = metadata
    ci = read_json(CAPTURES / "ev-7-2" / "run.json")["key_values"]
    vendor = read_json(CAPTURES / "ev-7-1" / "vendor-export.json")
    report = {
        "source_capture_hashes": source_hashes(*sources),
        "screenshot_status": screenshot_status["status"],
        "vendors": ["langfuse", "langsmith"],
    }
    artifacts["package-report.json"] = report
    write_capture_package(
        "ev-d5-vendors-ci",
        command="uv run --frozen python scripts/build_demo_packages.py",
        stdout="D5 · REPLAY · exports vendor reales y CI gate local con las dos fixtures.\n",
        provider="langfuse+langsmith",
        key_values={
            "dataset_cases": vendor["dataset_cases"],
            "runs": vendor["runs_per_vendor"] * len(vendor["vendors_completed"]),
            "regressive_exit": ci["regressive_exit_code"],
            "fixed_exit": ci["fixed_exit_code"],
        },
        artifacts=artifacts,
        run_extra={"capture_mode": "replay", "redaction_status": "passed", **report},
    )


def main() -> None:
    build_d1()
    build_d2()
    build_d3()
    build_d4()
    build_d5()
    print("Cinco paquetes editoriales construidos.")


if __name__ == "__main__":
    main()
