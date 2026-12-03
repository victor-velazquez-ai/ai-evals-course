"""Comprobación offline multiplataforma (Windows, macOS, Linux).

    uv run --frozen python scripts/check.py

No necesita claves ni red y no escribe fuera del repositorio, salvo el espejo
editorial cuando COURSE_STUDIO_ASSETS está definida. Pasos:

1. `uv lock --check --offline`: el lock coincide con `pyproject.toml`.
2. Ruff.
3. La suite offline (la misma selección que el job `evals` de GitHub Actions).
4. Realismo de datos (oraciones repetidas).
5. INDEX editorial (solo con COURSE_STUDIO_ASSETS) y validación de datos, las 16
   capturas, los cinco paquetes, sus manifests y, con esa variable, el espejo.

El gate (`pytest -m gate`) no entra: con los outputs congelados actuales bloquea
por diseño (ver README, «CI gate»).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OFFLINE = "not live and not vendor and not optional and not heavy and not gate"


def _uv() -> str | None:
    # `uv run` exporta UV con la ruta del binario que lo ejecutó.
    return os.getenv("COURSE_UV") or os.getenv("UV") or shutil.which("uv")


def _steps() -> list[tuple[str, list[str]]]:
    python = sys.executable
    steps: list[tuple[str, list[str]]] = []
    uv = _uv()
    if uv:
        steps.append(("uv lock --check", [uv, "lock", "--check", "--offline"]))
    else:
        print("uv no está en PATH: se omite `uv lock --check`.", flush=True)
    steps += [
        ("ruff", [python, "-m", "ruff", "check", "."]),
        ("pytest offline", [python, "-m", "pytest", "-m", OFFLINE]),
        ("realismo de datos", [python, "scripts/check_repeated_sentences.py"]),
    ]
    if os.getenv("COURSE_STUDIO_ASSETS", "").strip():
        steps.append(("INDEX editorial", [python, "scripts/build_index.py"]))
    steps.append(("validate_artifacts", [python, "scripts/validate_artifacts.py"]))
    return steps


def main() -> int:
    environment = os.environ.copy()
    environment.update({"PYTHONUTF8": "1", "DO_NOT_TRACK": "1"})
    for label, command in _steps():
        print(f"\n== {label}", flush=True)
        code = subprocess.run(command, cwd=ROOT, env=environment, check=False).returncode
        if code:
            print(f"Falló: {label} (código {code}).", file=sys.stderr)
            return code
    print("\nCheck offline completo.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
