"""Outputs reales Northstar para las lecciones; no re-embebe ni llama un modelo.

Las respuestas las produjo el generador del curso 03 (prompt, contexto y validador
de citas portados de `rag-knowledge-base-course@b72f481`) con `gpt-6-luna`, y
quedaron congeladas en `data/lessons/northstar-outputs.jsonl`. Aquí solo se
traducen al contrato común del harness con el mapeo fijado en
`data/lessons/lesson-plan.json` (`adapter_mapping.northstar`).

- v1 = `ns-dense-top1-norouter`: solo dense, top-1, sin router de abstención.
- v2 = `ns-capstone`: capstone rag-7-2 (híbrido RRF, router predeclarado, top-3).
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from ..config import DATA_ROOT
from ..data import northstar_gold, read_jsonl

VERSIONS = {"v1": "ns-dense-top1-norouter", "v2": "ns-capstone"}
OUTPUTS_PATH = DATA_ROOT / "lessons" / "northstar-outputs.jsonl"


@lru_cache(maxsize=1)
def _outputs() -> dict[tuple[str, str], dict[str, Any]]:
    return {(row["configuration"], row["query_id"]): row for row in read_jsonl(OUTPUTS_PATH)}


def cited_span_ids(output: dict[str, Any]) -> list[str]:
    """Span ids citados tal como los escribió el modelo, únicos y en orden."""
    values: list[str] = []
    for claim in output.get("claims", []):
        for citation in claim.get("citations", []):
            value = str(citation.get("span_id", ""))
            if value not in values:
                values.append(value)
    return values


def to_record(row: dict[str, Any], version: str) -> dict[str, Any]:
    output = row["output"]
    if output["generator_called"]:
        contexts = [item["chunk_id"] for item in row["context"]]
    else:
        contexts = list(row["retrieved_top"])
    return {
        "trace_id": f"northstar-{version}-{row['query_id']}",
        "query_id": row["query_id"],
        "question": row["question"],
        "category": row["category"],
        "expected_status": row["expected_status"],
        "observed_status": output["status"],
        "answer": output["answer"],
        "citation_ids": cited_span_ids(output),
        "retrieved_context_ids": contexts,
        "role": row["role"],
        "tenant_id": row["tenant_id"],
        "version": version,
        "configuration": row["configuration"],
        "route_status": row["route_status"],
        "generator_called": output["generator_called"],
        "claims": output.get("claims", []),
        "course03_citation_report": output.get("citation_report"),
        "model_id": output.get("model_id"),
        "source_replay": "data/lessons/northstar-outputs.jsonl",
    }


def replay_northstar(version: str) -> list[dict[str, Any]]:
    """Las 50 preguntas del gold, en orden, con el output real de esa versión."""
    if version not in VERSIONS:
        raise ValueError("version debe ser v1 o v2")
    outputs = _outputs()
    configuration = VERSIONS[version]
    return [
        to_record(outputs[(configuration, item["query_id"])], version) for item in northstar_gold()
    ]
