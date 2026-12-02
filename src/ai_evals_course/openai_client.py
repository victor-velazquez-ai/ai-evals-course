"""Responses API con JSON Schema, caché por request hash y ledger obligatorio."""

from __future__ import annotations

import json
import math
import time
from copy import deepcopy
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .config import ARTIFACTS_ROOT, OPENAI_MODEL
from .ledger import OpenAILedger, file_lock
from .manifests import canonical_json_bytes, sha256_bytes, write_json

INPUT_USD_PER_MILLION = 0.10
CACHED_INPUT_USD_PER_MILLION = 0.01
CACHE_WRITE_USD_PER_MILLION = 0.125
OUTPUT_USD_PER_MILLION = 0.50


@dataclass(frozen=True)
class CachedResponse:
    parsed: Any
    output_text: str
    model_id: str
    response_id: str
    request_hash: str
    cache_hit: bool
    input_tokens: int
    cached_input_tokens: int
    cache_write_tokens: int
    output_tokens: int
    reasoning_tokens: int
    cost_usd: float


@dataclass(frozen=True)
class CachedEmbedding:
    vector: list[float]
    model_id: str
    request_hash: str
    cache_hit: bool
    input_tokens: int
    cost_usd: float


def request_hash(payload: dict[str, Any]) -> str:
    return sha256_bytes(canonical_json_bytes({"kind": "responses", "payload": payload}))


def strict_json_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Completa el contrato strict que proveedores de Pydantic pueden omitir."""
    normalized = deepcopy(schema)

    def visit(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "object" or "properties" in node:
                properties = node.get("properties", {})
                node["additionalProperties"] = False
                node["required"] = list(properties)
            for value in node.values():
                visit(value)
        elif isinstance(node, list):
            for value in node:
                visit(value)

    visit(normalized)
    return normalized


def _usage_value(value: Any, name: str, default: int = 0) -> int:
    if value is None:
        return default
    if isinstance(value, dict):
        return int(value.get(name, default) or default)
    return int(getattr(value, name, default) or default)


def _observed_usage(response: Any) -> dict[str, int]:
    usage = getattr(response, "usage", None)
    input_tokens = _usage_value(usage, "input_tokens")
    output_tokens = _usage_value(usage, "output_tokens")
    input_details = getattr(usage, "input_tokens_details", None)
    output_details = getattr(usage, "output_tokens_details", None)
    return {
        "input_tokens": input_tokens,
        "cached_input_tokens": _usage_value(input_details, "cached_tokens"),
        "cache_write_tokens": _usage_value(input_details, "cache_write_tokens"),
        "output_tokens": output_tokens,
        "reasoning_tokens": _usage_value(output_details, "reasoning_tokens"),
    }


def _cost(usage: dict[str, int]) -> float:
    uncached = max(0, usage["input_tokens"] - usage["cached_input_tokens"])
    value = (
        uncached * INPUT_USD_PER_MILLION
        + usage["cached_input_tokens"] * CACHED_INPUT_USD_PER_MILLION
        + usage["cache_write_tokens"] * CACHE_WRITE_USD_PER_MILLION
        + usage["output_tokens"] * OUTPUT_USD_PER_MILLION
    ) / 1_000_000
    return round(value, 10)


def structured_response(
    *,
    lesson_id: str,
    instructions: str,
    user_input: str,
    schema_name: str,
    schema: dict[str, Any],
    max_output_tokens: int = 256,
    lesson_cap_usd: float = 0.22,
    live: bool = False,
    cache_root: str | Path | None = None,
    repetition: int = 1,
) -> CachedResponse:
    """Ejecuta o reproduce una respuesta estricta; nunca registra la clave.

    `repetition` > 1 entra solo en la clave de caché, no en el payload enviado:
    cada repetición es una llamada real e independiente con el mismo request.
    La repetición 1 conserva el hash histórico.
    """
    payload = {
        "model": OPENAI_MODEL,
        "instructions": instructions,
        "input": user_input,
        "reasoning": {"effort": "none"},
        "temperature": 0,
        "max_output_tokens": max_output_tokens,
        "store": False,
        "text": {
            "format": {
                "type": "json_schema",
                "name": schema_name,
                "strict": True,
                "schema": strict_json_schema(schema),
            }
        },
    }
    if repetition == 1:
        digest = request_hash(payload)
    else:
        digest = sha256_bytes(
            canonical_json_bytes(
                {"kind": "responses", "payload": payload, "repetition": repetition}
            )
        )
    root = Path(cache_root or ARTIFACTS_ROOT / "cache" / "openai")
    cache_path = root / f"{digest}.json"
    failed_path = root / f"failed-{digest}.json"
    with file_lock(cache_path.with_suffix(".lock")):
        if cache_path.exists():
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            return CachedResponse(**{**cached, "cache_hit": True})
        if failed_path.exists():
            # Un intento real que devolvió JSON inválido o truncado queda registrado:
            # el replay reproduce el mismo fallo sin volver a llamar al modelo.
            failure = json.loads(failed_path.read_text(encoding="utf-8"))
            raise json.JSONDecodeError(
                f"recorded failure {digest[:12]} ({failure.get('status')})",
                failure.get("output_text") or "",
                0,
            )
        if not live:
            raise RuntimeError(f"Cache miss {digest[:12]}; repita con --live")

        from openai import OpenAI

        estimated_input = math.ceil(len(json.dumps(payload, ensure_ascii=False)) / 4) + 128
        estimated_cost = (
            estimated_input * INPUT_USD_PER_MILLION + max_output_tokens * OUTPUT_USD_PER_MILLION
        ) / 1_000_000
        ledger = OpenAILedger()
        reservation = ledger.reserve(
            request_hash=digest,
            lesson_id=lesson_id,
            estimated_max_usd=estimated_cost,
            lesson_cap_usd=lesson_cap_usd,
        )
        reconciled = False
        try:
            client = OpenAI()
            last_error: Exception | None = None
            for attempt in range(3):
                try:
                    response = client.responses.create(**payload)
                    break
                except Exception as exc:
                    last_error = exc
                    if attempt == 2:
                        raise
                    time.sleep(1 + attempt)
            else:  # pragma: no cover
                raise last_error or RuntimeError("Responses API no devolvió resultado")
            output_text = response.output_text
            usage = _observed_usage(response)
            observed_cost = _cost(usage)
            try:
                parsed = json.loads(output_text)
            except json.JSONDecodeError:
                ledger.finish(
                    reservation,
                    status="invalid_or_truncated_json",
                    model_id=str(response.model),
                    response_id=str(response.id),
                    cost_usd=observed_cost,
                    **usage,
                )
                reconciled = True
                write_json(
                    failed_path,
                    {
                        "request_hash": digest,
                        "status": "invalid_or_truncated_json",
                        "model_id": str(response.model),
                        "response_id": str(response.id),
                        "cost_usd": observed_cost,
                        "max_output_tokens": max_output_tokens,
                        "output_text": output_text,
                        **usage,
                    },
                )
                raise
            result = CachedResponse(
                parsed=parsed,
                output_text=output_text,
                model_id=str(response.model),
                response_id=str(response.id),
                request_hash=digest,
                cache_hit=False,
                cost_usd=observed_cost,
                **usage,
            )
            write_json(cache_path, asdict(result))
            ledger.finish(
                reservation,
                status="ok",
                model_id=result.model_id,
                response_id=result.response_id,
                cost_usd=result.cost_usd,
                **usage,
            )
            reconciled = True
            return result
        except Exception as exc:
            if not reconciled:
                ledger.fail(reservation, type(exc).__name__)
            raise


@dataclass(frozen=True)
class CachedToolStep:
    """Un turno de Responses API con function calling, normalizado para caché."""

    items: list[dict[str, Any]]
    model_id: str
    response_id: str
    request_hash: str
    cache_hit: bool
    input_tokens: int
    cached_input_tokens: int
    cache_write_tokens: int
    output_tokens: int
    reasoning_tokens: int
    cost_usd: float


def _normalized_output_items(response: Any) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for item in getattr(response, "output", None) or []:
        kind = getattr(item, "type", None)
        if kind == "function_call":
            items.append(
                {
                    "type": "function_call",
                    "call_id": str(item.call_id),
                    "name": str(item.name),
                    "arguments": str(item.arguments),
                }
            )
        elif kind == "message":
            text = "".join(
                str(getattr(part, "text", "") or "") for part in getattr(item, "content", []) or []
            )
            items.append({"type": "message", "text": text})
    return items


def tool_step_response(
    *,
    lesson_id: str,
    instructions: str,
    input_items: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    tool_choice: str = "required",
    max_output_tokens: int = 512,
    lesson_cap_usd: float = 0.15,
    live: bool = False,
    cache_root: str | Path | None = None,
) -> CachedToolStep:
    """Ejecuta o reproduce un turno con tools; mismo ledger y caché por request hash."""
    payload = {
        "model": OPENAI_MODEL,
        "instructions": instructions,
        "input": input_items,
        "tools": tools,
        "tool_choice": tool_choice,
        "reasoning": {"effort": "none"},
        "temperature": 0,
        "max_output_tokens": max_output_tokens,
        "store": False,
    }
    digest = request_hash(payload)
    root = Path(cache_root or ARTIFACTS_ROOT / "cache" / "openai")
    cache_path = root / f"tools-{digest}.json"
    with file_lock(cache_path.with_suffix(".lock")):
        if cache_path.exists():
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            return CachedToolStep(**{**cached, "cache_hit": True})
        if not live:
            raise RuntimeError(f"Cache miss tools {digest[:12]}; repita con --live")

        from openai import OpenAI

        estimated_input = math.ceil(len(json.dumps(payload, ensure_ascii=False)) / 4) + 128
        estimated_cost = (
            estimated_input * INPUT_USD_PER_MILLION + max_output_tokens * OUTPUT_USD_PER_MILLION
        ) / 1_000_000
        ledger = OpenAILedger()
        reservation = ledger.reserve(
            request_hash=digest,
            lesson_id=lesson_id,
            estimated_max_usd=estimated_cost,
            lesson_cap_usd=lesson_cap_usd,
        )
        try:
            client = OpenAI()
            for attempt in range(3):
                try:
                    response = client.responses.create(**payload)
                    break
                except Exception:
                    if attempt == 2:
                        raise
                    time.sleep(1 + attempt)
            usage = _observed_usage(response)
            result = CachedToolStep(
                items=_normalized_output_items(response),
                model_id=str(response.model),
                response_id=str(response.id),
                request_hash=digest,
                cache_hit=False,
                cost_usd=_cost(usage),
                **usage,
            )
            write_json(cache_path, asdict(result))
            ledger.finish(
                reservation,
                status="ok",
                model_id=result.model_id,
                response_id=result.response_id,
                cost_usd=result.cost_usd,
                **usage,
            )
            return result
        except Exception as exc:
            ledger.fail(reservation, type(exc).__name__)
            raise


def budgeted_embedding(
    text: str,
    *,
    lesson_id: str = "ev-6-1",
    live: bool = False,
    cache_root: str | Path | None = None,
) -> CachedEmbedding:
    """Crea o reproduce text-embedding-3-small bajo el mismo ledger."""
    model = "text-embedding-3-small"
    payload = {"kind": "embedding", "model": model, "input": text}
    digest = sha256_bytes(canonical_json_bytes(payload))
    root = Path(cache_root or ARTIFACTS_ROOT / "cache" / "openai")
    cache_path = root / f"embedding-{digest}.json"
    with file_lock(cache_path.with_suffix(".lock")):
        if cache_path.exists():
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            return CachedEmbedding(**{**cached, "cache_hit": True})
        if not live:
            raise RuntimeError(f"Cache miss embedding {digest[:12]}; repita con --live")

        from openai import OpenAI

        estimated_tokens = math.ceil(len(text) / 4) + 8
        estimated_cost = estimated_tokens * 0.02 / 1_000_000
        ledger = OpenAILedger()
        reservation = ledger.reserve(
            request_hash=digest,
            lesson_id=lesson_id,
            estimated_max_usd=estimated_cost,
            lesson_cap_usd=0.18,
        )
        try:
            client = OpenAI()
            response = client.embeddings.create(model=model, input=text)
            input_tokens = int(response.usage.prompt_tokens)
            cost = round(input_tokens * 0.02 / 1_000_000, 10)
            result = CachedEmbedding(
                vector=list(response.data[0].embedding),
                model_id=str(response.model),
                request_hash=digest,
                cache_hit=False,
                input_tokens=input_tokens,
                cost_usd=cost,
            )
            write_json(cache_path, asdict(result))
            ledger.finish(
                reservation,
                status="ok",
                model_id=result.model_id,
                input_tokens=input_tokens,
                output_tokens=0,
                cost_usd=cost,
            )
            return result
        except Exception as exc:
            ledger.fail(reservation, type(exc).__name__)
            raise
