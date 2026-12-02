"""Valida datos congelados y los 16 paquetes de captura sin red."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ai_evals_course.manifests import sha256_file, verify_file_manifest  # noqa: E402

LESSONS = tuple(
    f"ev-{section}-{lesson}"
    for section, count in ((1, 2), (2, 2), (3, 2), (4, 2), (5, 3), (6, 3), (7, 2))
    for lesson in range(1, count + 1)
)
DEMO_PACKAGES = (
    "ev-d1-error-analysis",
    "ev-d2-deterministic",
    "ev-d3-judge",
    "ev-d4-frameworks",
    "ev-d5-vendors-ci",
)


def main() -> None:
    errors = []
    provenance = json.loads((ROOT / "data/provenance.json").read_text(encoding="utf-8"))
    for item in provenance["files"]:
        actual = sha256_file(ROOT / item["destination_path"])
        if actual != item["destination_sha256"]:
            errors.append(f"provenance: {item['destination_path']}")
    for lesson in LESSONS:
        folder = ROOT / "artifacts/captures" / lesson
        if not folder.exists():
            errors.append(f"falta captura {lesson}")
            continue
        errors.extend(f"{lesson}: {message}" for message in verify_file_manifest(folder))
        run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
        if run["exit_code"] != 0:
            errors.append(f"{lesson}: exit_code != 0")
        if len(run.get("key_values", {})) < 3:
            errors.append(f"{lesson}: menos de tres key_values")
        mirror = ROOT.parent / "AI-academy-n-coach/video-studio/assets/ev-es" / lesson
        if not mirror.exists() or sha256_file(mirror / "manifest.json") != sha256_file(
            folder / "manifest.json"
        ):
            errors.append(f"{lesson}: espejo ausente o distinto")
    for package in DEMO_PACKAGES:
        folder = ROOT / "artifacts/captures" / package
        if not folder.exists():
            errors.append(f"falta paquete {package}")
            continue
        errors.extend(f"{package}: {message}" for message in verify_file_manifest(folder))
    tracked_roots = ("data", "artifacts", "exercises", "src", "tests")
    for name in tracked_roots:
        for path in (ROOT / name).rglob("*.csv"):
            if b"\r\n" in path.read_bytes():
                errors.append(f"CSV no está en LF: {path.relative_to(ROOT)}")
    ledger = json.loads((ROOT / "artifacts/ledger/openai-ledger.json").read_text(encoding="utf-8"))
    if ledger["reservations"]:
        errors.append("ledger: hay reservas sin reconciliar")
    screenshots = [
        path
        for vendor in ("langfuse", "langsmith")
        for path in (ROOT / "artifacts/captures/ev-7-1").glob(f"{vendor}-*.png")
    ]
    if screenshots and len(screenshots) < 2:
        errors.append("ev-7-1: si hay screenshots, debe existir al menos uno por vendor")
    if errors:
        raise SystemExit("\n".join(errors))
    print("Datos, 16 capturas, cinco paquetes, manifests y espejos válidos.")


if __name__ == "__main__":
    main()
