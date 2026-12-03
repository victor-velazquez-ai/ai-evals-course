"""Refresca el manifest (y el espejo, si COURSE_STUDIO_ASSETS existe) tras depositar screenshots reales."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ai_evals_course.config import VIDEO_ASSETS_ROOT  # noqa: E402
from ai_evals_course.manifests import build_file_manifest, write_json  # noqa: E402


def main() -> None:
    lesson_id = sys.argv[1] if len(sys.argv) > 1 else "ev-7-1"
    source = ROOT / "artifacts" / "captures" / lesson_id
    write_json(source / "manifest.json", build_file_manifest(source))
    if VIDEO_ASSETS_ROOT is None:
        print(f"manifest actualizado: {lesson_id}")
        return
    destination = VIDEO_ASSETS_ROOT / lesson_id
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(source, destination)
    print(f"manifest y espejo actualizados: {lesson_id}")


if __name__ == "__main__":
    main()
