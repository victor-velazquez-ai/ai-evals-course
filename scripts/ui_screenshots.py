"""Captura UIs reales con el Microsoft Edge instalado; no descarga navegador."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
PROFILE = Path(r"C:\Users\rotci\Documents\AI\_edge-profile-cursos")
ROOT = Path(__file__).resolve().parents[1]


def urls_from_export(report: dict) -> list[tuple[str, str]]:
    values = []
    for vendor in ("langfuse", "langsmith"):
        for run in report.get(vendor, {}).get("runs", []):
            url = run.get("experiment_url") or run.get("dataset_run_url")
            if url:
                values.append((f"{vendor}-{run['version']}", url))
    return values


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--export", type=Path, default=ROOT / "artifacts/vendors/vendor-export.json"
    )
    parser.add_argument("--output-dir", type=Path, default=ROOT / "artifacts/captures/ev-7-1")
    parser.add_argument("--print-only", action="store_true")
    args = parser.parse_args()
    report = json.loads(args.export.read_text(encoding="utf-8"))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    commands = []
    for name, url in urls_from_export(report):
        output = (args.output_dir / f"{name}.png").resolve()
        command = [
            str(EDGE),
            "--headless=new",
            f"--screenshot={output}",
            "--window-size=1920,1080",
            "--virtual-time-budget=8000",
            f"--user-data-dir={PROFILE}",
            url,
        ]
        commands.append(
            {
                "name": name,
                "url": url,
                "argv": command,
                "command": subprocess.list2cmdline(command),
            }
        )
    (args.output_dir / "ui-screenshot-commands.json").write_text(
        json.dumps(commands, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    if not args.print_only:
        for item in commands:
            subprocess.run(item["argv"], check=True)
    for item in commands:
        print(item["command"])


if __name__ == "__main__":
    main()
