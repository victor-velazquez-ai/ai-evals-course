"""Candado compartido de máquina y puerta de memoria para trabajos pesados."""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .config import MACHINE_HEAVY_LOCK, available_memory_mb


@contextmanager
def heavy_lock(
    operation: str,
    *,
    lock_path: str | Path = MACHINE_HEAVY_LOCK,
    minimum_available_mb: float = 4000.0,
    stale_seconds: float = 30 * 60,
    timeout_seconds: float = 30 * 60,
) -> Iterator[dict[str, Any]]:
    """Adquiere el lock por creación exclusiva, con heartbeat y límite de 30 min.

    Sin COURSE_HEAVY_LOCK el lock vive en `.coord/` del repo y no se espera RAM libre:
    la puerta de 4,000 MB coordina la máquina compartida del autor, no la del alumno.
    """
    memory_gate = bool(os.getenv("COURSE_HEAVY_LOCK", "").strip())
    path = Path(lock_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex
    started = time.monotonic()
    while True:
        try:
            with path.open("x", encoding="utf-8", newline="\n") as handle:
                json.dump(
                    {
                        "course": "ev",
                        "operation": operation,
                        "pid": os.getpid(),
                        "token": token,
                        "acquired_at_utc": datetime.now(UTC).isoformat(),
                    },
                    handle,
                    sort_keys=True,
                )
                handle.write("\n")
            break
        except FileExistsError:
            try:
                stale = time.time() - path.stat().st_mtime > stale_seconds
            except FileNotFoundError:
                continue
            if stale:
                with suppress(FileNotFoundError):
                    path.unlink()
                continue
            if time.monotonic() - started >= timeout_seconds:
                raise TimeoutError(f"No se pudo adquirir {path}") from None
            time.sleep(2)

    stop = threading.Event()

    def heartbeat() -> None:
        while not stop.wait(60):
            with suppress(FileNotFoundError):
                path.touch()

    thread = threading.Thread(target=heartbeat, daemon=True)
    thread.start()
    try:
        while True:
            available = available_memory_mb()
            if not memory_gate or available < 0 or available >= minimum_available_mb:
                break
            if time.monotonic() - started >= timeout_seconds:
                raise TimeoutError("No se alcanzaron 4,000 MB de RAM disponible")
            time.sleep(15)
        yield {
            "operation": operation,
            "minimum_available_mb": minimum_available_mb,
            "available_memory_mb": round(available, 2),
        }
    finally:
        stop.set()
        thread.join(timeout=1)
        try:
            owner = json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            owner = {}
        if owner.get("token") == token:
            path.unlink(missing_ok=True)
