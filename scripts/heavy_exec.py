"""Ejecuta un comando pesado bajo el lock compartido de máquina."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ai_evals_course.heavy import heavy_lock  # noqa: E402


def main() -> None:
    command = sys.argv[1:]
    if not command:
        raise SystemExit("Uso: heavy_exec.py COMANDO [ARGS]")
    with heavy_lock(" ".join(command[:3])):
        completed = subprocess.run(command, check=False)
    raise SystemExit(completed.returncode)


if __name__ == "__main__":
    main()
