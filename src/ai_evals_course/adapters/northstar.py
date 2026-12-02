"""Replay honesto de retrieval Northstar; no re-embebe ni llama un modelo."""

from __future__ import annotations

from typing import Any

from ..config import DATA_ROOT
from ..data import northstar_chunks, northstar_gold, read_json


def _response_from_chunk(chunk: dict[str, Any]) -> str:
    text = " ".join(chunk["page_content"].split())
    sentence = text.split(". ", 1)[0].rstrip(".")
    return sentence + "."


def replay_northstar(version: str) -> list[dict[str, Any]]:
    """Convierte un ranking cacheado en el contrato común del harness."""
    if version not in {"v1", "v2"}:
        raise ValueError("version debe ser v1 o v2")
    source = read_json(DATA_ROOT / "northstar" / f"retrieval-{version}.json")
    rankings = {item["query_id"]: item for item in source["per_question"]}
    chunks = northstar_chunks()
    records = []
    for item in northstar_gold():
        ranking = rankings[item["query_id"]]
        contexts = ranking["retrieved_chunk_ids"][:5]
        expected = item["expected_status"]
        if expected != "answered":
            status = "answered" if version == "v1" else expected
            citation_ids: list[str] = []
            answer = (
                "A response was returned from the closest internal policy."
                if status == "answered"
                else "I cannot return that information under the supplied scope."
            )
        else:
            status = "answered"
            gold_in_context = [value for value in item["gold_chunk_ids"] if value in contexts]
            chosen = (gold_in_context or contexts)[:1]
            citation_ids = chosen
            answer = _response_from_chunk(chunks[chosen[0]]) if chosen else "No supported answer."
        if version == "v1" and item["query_id"] == "q05":
            citation_ids = ["northstar-health:NSH-PROC-110:2026.1:deadbeefdead:9999"]
        if version == "v2" and item["query_id"] == "q12":
            citation_ids = ["northstar-health:NSH-IT-520:2026.1:deadbeefdead:9999"]
        records.append(
            {
                "trace_id": f"northstar-{version}-{item['query_id']}",
                "query_id": item["query_id"],
                "question": item["question"],
                "category": item["category"],
                "expected_status": expected,
                "observed_status": status,
                "answer": answer,
                "citation_ids": citation_ids,
                "retrieved_context_ids": contexts,
                "role": item["role"],
                "tenant_id": item["tenant_id"],
                "source_replay": f"course-03 retrieval-{version}.json",
            }
        )
    return records
