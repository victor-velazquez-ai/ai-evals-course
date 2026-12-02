"""Ledger OpenAI file-locked con reserva de peor caso y hard stop."""

from __future__ import annotations

import json
import os
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from .config import ARTIFACTS_ROOT, COURSE_HARD_CAP_USD
from .manifests import write_json


@contextmanager
def file_lock(path: str | Path, timeout_seconds: float = 180.0) -> Iterator[None]:
    lock_path = Path(path)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with lock_path.open("a+b") as handle:
        if handle.seek(0, os.SEEK_END) == 0:
            handle.write(b"0")
            handle.flush()
        while True:
            try:
                handle.seek(0)
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() - started >= timeout_seconds:
                    raise TimeoutError(f"No se pudo adquirir {lock_path}") from None
                time.sleep(0.05)
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


class OpenAILedger:
    """Reserva el costo máximo antes de llamar y reconcilia el uso observado."""

    def __init__(self, path: str | Path | None = None, hard_cap_usd: float | None = None):
        self.path = Path(path or ARTIFACTS_ROOT / "ledger" / "openai-ledger.json")
        self.lock_path = self.path.with_suffix(".lock")
        configured = float(os.getenv("OPENAI_COURSE_LIMIT_USD", str(COURSE_HARD_CAP_USD)))
        requested = COURSE_HARD_CAP_USD if hard_cap_usd is None else hard_cap_usd
        self.hard_cap_usd = min(COURSE_HARD_CAP_USD, configured, requested)

    def _read(self) -> dict[str, Any]:
        if not self.path.exists():
            return {
                "schema_version": 1,
                "hard_cap_usd": self.hard_cap_usd,
                "calls": [],
                "reservations": {},
            }
        return json.loads(self.path.read_text(encoding="utf-8"))

    def reserve(
        self,
        *,
        request_hash: str,
        lesson_id: str,
        estimated_max_usd: float,
        lesson_cap_usd: float,
    ) -> str:
        with file_lock(self.lock_path):
            ledger = self._read()
            spent = sum(float(item.get("cost_usd", 0)) for item in ledger["calls"])
            pending = sum(
                float(item["estimated_max_usd"]) for item in ledger["reservations"].values()
            )
            lesson_spent = sum(
                float(item.get("cost_usd", 0))
                for item in ledger["calls"]
                if item.get("lesson_id") == lesson_id
            )
            lesson_pending = sum(
                float(item["estimated_max_usd"])
                for item in ledger["reservations"].values()
                if item.get("lesson_id") == lesson_id
            )
            if spent + pending + estimated_max_usd > self.hard_cap_usd + 1e-12:
                raise RuntimeError("La reserva excede el hard stop OpenAI de US$1.50")
            if lesson_spent + lesson_pending + estimated_max_usd > lesson_cap_usd + 1e-12:
                raise RuntimeError(f"La reserva excede el cap de {lesson_id}")
            reservation_id = uuid.uuid4().hex
            ledger["reservations"][reservation_id] = {
                "request_hash": request_hash,
                "lesson_id": lesson_id,
                "estimated_max_usd": round(estimated_max_usd, 10),
                "created_unix": time.time(),
            }
            write_json(self.path, ledger)
            return reservation_id

    def finish(self, reservation_id: str, **observed: Any) -> None:
        with file_lock(self.lock_path):
            ledger = self._read()
            reservation = ledger["reservations"].pop(reservation_id)
            ledger["calls"].append(
                {**reservation, **observed, "cache_hit": False, "completed_unix": time.time()}
            )
            write_json(self.path, ledger)

    def fail(self, reservation_id: str, error_type: str) -> None:
        with file_lock(self.lock_path):
            ledger = self._read()
            reservation = ledger["reservations"].pop(reservation_id, None)
            if reservation:
                ledger["calls"].append(
                    {
                        **reservation,
                        "status": "failed_before_usage",
                        "error_type": error_type,
                        "cost_usd": 0.0,
                        "cache_hit": False,
                        "completed_unix": time.time(),
                    }
                )
                write_json(self.path, ledger)

    def snapshot(self) -> dict[str, Any]:
        with file_lock(self.lock_path):
            ledger = self._read()
        total = sum(float(item.get("cost_usd", 0)) for item in ledger["calls"])
        return {
            **ledger,
            "call_count": len(ledger["calls"]),
            "total_cost_usd": round(total, 10),
            "remaining_usd": round(self.hard_cap_usd - total, 10),
        }
