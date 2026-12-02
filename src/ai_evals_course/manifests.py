"""JSON con LF, hashes canónicos y manifests autocontenidos."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any


def canonical_json_bytes(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_json(path: str | Path, value: Any) -> None:
    """Escribe JSON atómicamente, ordenado y con fin de línea LF."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(value, handle, indent=2, sort_keys=True, ensure_ascii=False)
            handle.write("\n")
        os.replace(temporary_name, target)
    finally:
        Path(temporary_name).unlink(missing_ok=True)


def write_jsonl(path: str | Path, rows: list[dict[str, Any]]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")


def build_file_manifest(root: str | Path) -> dict[str, Any]:
    base = Path(root)
    files = []
    for path in sorted(item for item in base.rglob("*") if item.is_file()):
        relative = path.relative_to(base).as_posix()
        if relative == "manifest.json":
            continue
        files.append({"path": relative, "bytes": path.stat().st_size, "sha256": sha256_file(path)})
    package_hash = sha256_bytes(canonical_json_bytes(files))
    return {"schema_version": 1, "files": files, "package_sha256": package_hash}


def verify_file_manifest(root: str | Path) -> list[str]:
    base = Path(root)
    manifest_path = base / "manifest.json"
    if not manifest_path.exists():
        return ["manifest.json no existe"]
    expected = json.loads(manifest_path.read_text(encoding="utf-8"))
    actual = build_file_manifest(base)
    return [] if expected == actual else ["archivos, bytes o SHA-256 no coinciden"]


def git_state(root: str | Path) -> dict[str, Any]:
    base = Path(root)
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=base, capture_output=True, text=True, check=False
    )
    dirty = subprocess.run(
        ["git", "status", "--porcelain"], cwd=base, capture_output=True, text=True, check=False
    )
    return {
        "git_commit": commit.stdout.strip() if commit.returncode == 0 else "uncommitted",
        "git_dirty": bool(dirty.stdout.strip()),
    }
