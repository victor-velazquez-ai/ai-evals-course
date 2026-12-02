"""Lectores pequeños para los datos congelados."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from .config import DATA_ROOT


def read_json(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


@lru_cache(maxsize=1)
def northstar_gold() -> list[dict[str, Any]]:
    return read_jsonl(DATA_ROOT / "northstar" / "golden.jsonl")


@lru_cache(maxsize=1)
def northstar_chunks() -> dict[str, dict[str, Any]]:
    rows = read_jsonl(DATA_ROOT / "northstar" / "chunks.jsonl")
    return {row["chunk_id"]: row for row in rows}


@lru_cache(maxsize=1)
def meridian_cases() -> list[dict[str, Any]]:
    return read_json(DATA_ROOT / "meridian" / "cases.json")


@lru_cache(maxsize=1)
def calibration_labels() -> list[dict[str, Any]]:
    return read_jsonl(DATA_ROOT / "calibration" / "labels.jsonl")
