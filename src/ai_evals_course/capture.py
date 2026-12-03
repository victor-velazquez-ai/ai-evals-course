"""Paquete de evidencia por lección y, si COURSE_STUDIO_ASSETS existe, su espejo exacto."""

from __future__ import annotations

import json
import shutil
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .config import ARTIFACTS_ROOT, DATA_ROOT, PROJECT_ROOT, VIDEO_ASSETS_ROOT, package_versions
from .ledger import OpenAILedger
from .manifests import build_file_manifest, git_state, sha256_file, write_json


def data_hashes() -> dict[str, str]:
    paths = {
        "northstar_golden": DATA_ROOT / "northstar" / "golden.jsonl",
        "northstar_chunks": DATA_ROOT / "northstar" / "chunks.jsonl",
        "meridian_cases": DATA_ROOT / "meridian" / "cases.json",
        "calibration_labels": DATA_ROOT / "calibration" / "labels.jsonl",
        "calibration_v2_outputs": DATA_ROOT / "calibration" / "v2-outputs.jsonl",
        "meridian_tool_backend": DATA_ROOT / "meridian" / "tool-backend.json",
        "lesson_plan": DATA_ROOT / "lessons" / "lesson-plan.json",
        "lesson_northstar_outputs": DATA_ROOT / "lessons" / "northstar-outputs.jsonl",
        "lesson_meridian_outputs": DATA_ROOT / "lessons" / "meridian-outputs.jsonl",
    }
    return {name: sha256_file(path) for name, path in paths.items() if path.exists()}


def write_capture_package(
    lesson_id: str,
    *,
    command: str,
    stdout: str,
    stderr: str = "",
    exit_code: int = 0,
    provider: str = "none",
    model_id: str | None = None,
    duration_seconds: float = 0,
    key_values: Mapping[str, Any] | None = None,
    artifacts: Mapping[str, Any] | None = None,
    capture_dir: str | Path | None = None,
    stdout_ansi: str | None = None,
    run_extra: Mapping[str, Any] | None = None,
    mirror: bool = True,
) -> Path:
    target = Path(capture_dir or ARTIFACTS_ROOT / "captures" / lesson_id)
    target.mkdir(parents=True, exist_ok=True)
    for child in target.iterdir():
        if child.is_file():
            child.unlink()
        elif child.is_dir():
            shutil.rmtree(child)
    (target / "command.txt").write_text(command.rstrip() + "\n", encoding="utf-8", newline="\n")
    (target / "stdout.txt").write_text(stdout, encoding="utf-8", newline="\n")
    (target / "stderr.txt").write_text(stderr, encoding="utf-8", newline="\n")
    if stdout_ansi is not None:
        (target / "stdout.ansi").write_text(stdout_ansi, encoding="utf-8", newline="\n")

    ledger = OpenAILedger().snapshot()
    run = {
        "schema_version": 1,
        "lesson_id": lesson_id,
        "command": command,
        "exit_code": exit_code,
        "provider": provider,
        "model_id": model_id,
        "package_versions": package_versions(),
        "data_hashes": data_hashes(),
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "duration_seconds": round(duration_seconds, 6),
        "ledger_spend_usd": ledger["total_cost_usd"],
        "ledger_call_count": ledger["call_count"],
        "key_values": dict(key_values or {}),
        **git_state(PROJECT_ROOT),
        **dict(run_extra or {}),
    }
    write_json(target / "run.json", run)
    for relative, value in (artifacts or {}).items():
        output = target / relative
        output.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(value, Path):
            shutil.copy2(value, output)
        elif isinstance(value, bytes):
            output.write_bytes(value)
        elif isinstance(value, str):
            output.write_text(value, encoding="utf-8", newline="\n")
        else:
            write_json(output, value)
    write_json(target / "manifest.json", build_file_manifest(target))
    # El espejo editorial existe solo en la máquina del autor (COURSE_STUDIO_ASSETS).
    if mirror and VIDEO_ASSETS_ROOT is not None:
        destination = VIDEO_ASSETS_ROOT / lesson_id
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            shutil.rmtree(destination)
        shutil.copytree(target, destination)
    return target


def load_run(path: str | Path) -> dict[str, Any]:
    return json.loads((Path(path) / "run.json").read_text(encoding="utf-8"))
