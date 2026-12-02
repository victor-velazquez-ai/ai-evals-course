"""Recaptura las 16 lecciones offline/replay y prueba que el ledger no cambia."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LESSONS = tuple(
    f"ev-{section}-{lesson}"
    for section, count in ((1, 2), (2, 2), (3, 2), (4, 2), (5, 3), (6, 3), (7, 2))
    for lesson in range(1, count + 1)
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command: list[str]) -> None:
    completed = subprocess.run(command, cwd=ROOT, env=os.environ.copy(), check=False)
    if completed.returncode != 0:
        raise SystemExit(f"Falló ({completed.returncode}): {' '.join(command)}")


def main() -> None:
    for name in (
        "OPENAI_API_KEY",
        "LANGFUSE_PUBLIC_KEY",
        "LANGFUSE_SECRET_KEY",
        "LANGSMITH_API_KEY",
        "LANGCHAIN_API_KEY",
        "LANGSMITH_AGENT_ID",
        "LANGSMITH_AGENT_ENVIRONMENT",
    ):
        os.environ.pop(name, None)
    ledger_path = ROOT / "artifacts" / "ledger" / "openai-ledger.json"
    before = sha256(ledger_path)
    # Las capturas reales de UI (CDP) no se regeneran en replay: se preservan
    # porque write_capture_package vacía la carpeta de ev-7-1.
    vendor_capture = ROOT / "artifacts" / "captures" / "ev-7-1"
    ui_files = {
        path.name: path.read_bytes()
        for pattern in ("langfuse-*", "langsmith-*")
        for path in vendor_capture.glob(pattern)
        if path.suffix in {".png", ".json"}
    }
    for lesson in LESSONS:
        module = lesson.replace("-", "_")
        run(
            [
                sys.executable,
                "-m",
                f"ai_evals_course.demos.{module}",
                "--capture-dir",
                f"artifacts/captures/{lesson}",
            ]
        )
    after = sha256(ledger_path)
    if after != before:
        raise RuntimeError("Una recaptura replay modificó el ledger OpenAI")
    for name, content in ui_files.items():
        (vendor_capture / name).write_bytes(content)
    vendor_export = ROOT / "artifacts" / "vendors" / "vendor-export.json"
    run(
        [
            sys.executable,
            "scripts/ui_screenshots.py",
            "--print-only",
            "--export",
            str(vendor_export),
            "--output-dir",
            str(vendor_capture),
        ]
    )
    run([sys.executable, "scripts/refresh_capture_manifest.py", "ev-7-1"])
    run([sys.executable, "scripts/build_demo_packages.py"])
    run([sys.executable, "scripts/build_index.py"])
    snapshot = json.loads(ledger_path.read_text(encoding="utf-8"))
    print(
        f"Replay integral completo: {len(LESSONS)} lecciones; "
        f"ledger sin cambios ({len(snapshot['calls'])} entradas)."
    )


if __name__ == "__main__":
    main()
