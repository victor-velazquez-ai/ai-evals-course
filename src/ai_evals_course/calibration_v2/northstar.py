"""Respuestas Northstar producidas con el generador del curso 03 sobre sus rankings cacheados.

Las funciones de contexto, el prompt de generación y el validador de citas se portan
literalmente de `rag-knowledge-base-course` (commit b72f481):
`src/rag_course/generation/{context,answer,citations}.py`. La única diferencia de
transporte es que aquí la llamada pasa por la Responses API con JSON Schema estricto,
el ledger y la caché por request hash de este repo, en lugar de `ChatOpenAI.invoke`.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass
from typing import Any

from ..config import DATA_ROOT, OPENAI_MODEL
from ..data import northstar_chunks, northstar_gold, read_json
from ..openai_client import structured_response

BUILD_LESSON_ID = "ev-cal-v2-build"
MAX_GENERATION_ATTEMPTS = 3
BUILD_CAP_USD = 0.15

# Configuraciones con nombre estable; la descripción viaja en cada output.
CONFIGURATIONS = {
    "ns-capstone": (
        "Course-03 capstone (rag-7-2): hybrid pgvector + FTS + RRF with ACL in SQL, "
        "predeclared router (dense >= 0.45 or strict FTS; tenant/ACL catalog), "
        "generation over the top-3 hits with the capstone token budget; "
        "non-answered routes return the fixed course-03 abstention without a model call."
    ),
    "ns-dense-top1-norouter": (
        "Weaker course-03 configuration: secured dense retrieval only (rag-3-1, ACL in SQL), "
        "no hybrid, no reranking, top-k=1 passage, and no abstention router: "
        "the generator is always called with expected_status=answered."
    ),
}

PUBLIC_ABSTENTIONS = {
    "not_in_documents": "No está respaldado por los documentos disponibles.",
    "not_authorized": "No hay evidencia autorizada disponible para responder.",
    "retrieval_error": "No fue posible consultar la base de conocimiento.",
    "conflict": "Los documentos autorizados contienen revisiones en conflicto.",
}


@dataclass(frozen=True)
class Passage:
    chunk_id: str
    document_id: str
    revision: str
    page_start: int
    page_end: int
    text: str
    span_id: str


@dataclass(frozen=True)
class ContextEntry:
    ref: str
    passage: Passage
    token_count: int


def estimate_tokens(text: str) -> int:
    """Igual que el curso 03: estimación conservadora, no un tokenizer."""
    return max(1, math.ceil(len(text.encode("utf-8")) / 4))


def _content_key(passage: Passage) -> str:
    normalised = " ".join(passage.text.split()).casefold().encode("utf-8")
    return hashlib.sha256(normalised).hexdigest()


def passage_from_chunk(chunk_id: str) -> Passage:
    row = northstar_chunks()[chunk_id]
    metadata = row["metadata"]
    return Passage(
        chunk_id=chunk_id,
        document_id=str(metadata["document_id"]),
        revision=str(metadata.get("revision", 1)),
        page_start=int(metadata.get("page_start", 1)),
        page_end=int(metadata.get("page_end", metadata.get("page_start", 1))),
        text=str(row["page_content"]),
        span_id=str(metadata.get("span_id") or chunk_id),
    )


def build_context(
    passages: list[Passage], *, token_budget: int
) -> tuple[list[ContextEntry], list[dict[str, str]]]:
    entries: list[ContextEntry] = []
    discarded: list[dict[str, str]] = []
    seen: set[str] = set()
    used = 0
    for passage in passages:
        key = _content_key(passage)
        if key in seen:
            discarded.append({"chunk_id": passage.chunk_id, "reason": "duplicate_content"})
            continue
        seen.add(key)
        ref = f"S{len(entries) + 1}"
        header = (
            f"[{ref}] document={passage.document_id} revision={passage.revision} "
            f"pages={passage.page_start}-{passage.page_end} span={passage.span_id}\n"
        )
        cost = estimate_tokens(header + passage.text)
        if used + cost > token_budget:
            discarded.append({"chunk_id": passage.chunk_id, "reason": "context_budget"})
            continue
        entries.append(ContextEntry(ref, passage, cost))
        used += cost
    return entries, discarded


def prompt_text(entries: list[ContextEntry]) -> str:
    blocks = []
    for entry in entries:
        passage = entry.passage
        blocks.append(
            f"[{entry.ref}] document={passage.document_id} revision={passage.revision} "
            f"pages={passage.page_start}-{passage.page_end} span={passage.span_id}\n"
            f"{passage.text}"
        )
    return "\n\n".join(blocks)


def generation_messages(question: str, entries: list[ContextEntry]) -> tuple[str, str]:
    """Prompt literal del curso 03 con expected_status='answered'."""
    expected_status = "answered"
    contract = {
        "status": expected_status,
        "answer": "string",
        "claims": [
            {
                "text": "claim verificable",
                "citations": [
                    {
                        "ref": "S1",
                        "document_id": "exacto",
                        "revision": "exacta",
                        "page": 1,
                        "span_id": "exacto",
                    }
                ],
            }
        ],
    }
    system = (
        "Responde solo con el contexto autorizado. Cada claim verificable debe citar uno o más "
        "spans usando exactamente sus metadatos. Devuelve exclusivamente JSON válido con este "
        f"contrato: {json.dumps(contract, ensure_ascii=False)}. "
        "Copia revision exactamente como string; una revisión con punto, por ejemplo 2026.1, "
        "debe llevar comillas JSON. "
        f"El status debe ser {expected_status}. No inventes identificadores."
    )
    user = f"Contexto:\n{prompt_text(entries)}\n\nPregunta: {question}"
    return system, user


ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["answered", "conflict"]},
        "answer": {"type": "string"},
        "claims": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "citations": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "ref": {"type": "string"},
                                "document_id": {"type": "string"},
                                "revision": {"type": "string"},
                                "page": {"type": "integer"},
                                "span_id": {"type": "string"},
                            },
                        },
                    },
                },
            },
        },
    },
}


def validate_citations(claims: list[dict[str, Any]], entries: list[ContextEntry]) -> dict[str, Any]:
    """Validador literal del curso 03 (citations.py) sobre el JSON devuelto."""
    by_ref = {entry.ref: entry for entry in entries}
    errors: list[str] = []
    total = valid = covered = 0
    verifiable = len(claims)
    for index, claim in enumerate(claims, 1):
        claim_has_valid = False
        for citation in claim.get("citations", []):
            total += 1
            entry = by_ref.get(citation.get("ref"))
            if entry is None:
                errors.append(f"claim {index}: ref {citation.get('ref')} no estuvo en contexto")
                continue
            passage = entry.passage
            matches = (
                citation.get("document_id") == passage.document_id
                and str(citation.get("revision")) == passage.revision
                and passage.page_start <= int(citation.get("page", -1)) <= passage.page_end
                and citation.get("span_id") == passage.span_id
            )
            if not matches:
                errors.append(f"claim {index}: metadatos no coinciden para {citation.get('ref')}")
                continue
            valid += 1
            claim_has_valid = True
        if claim_has_valid:
            covered += 1
        elif not claim.get("citations"):
            errors.append(f"claim {index}: claim verificable sin cita")
    return {
        "valid": not errors,
        "citation_validity": valid / total if total else float(not verifiable),
        "citation_coverage": covered / verifiable if verifiable else 1.0,
        "errors": errors,
    }


def _rankings(name: str) -> dict[str, dict[str, Any]]:
    source = read_json(DATA_ROOT / "northstar" / name)
    return {item["query_id"]: item for item in source["per_question"]}


def _chunk_view(chunk_id: str) -> dict[str, Any]:
    row = northstar_chunks()[chunk_id]
    metadata = row["metadata"]
    return {
        "chunk_id": chunk_id,
        "document_id": metadata["document_id"],
        "title": metadata.get("title"),
        "revision": str(metadata.get("revision")),
        "document_status": metadata.get("status"),
        "effective_date": metadata.get("effective_date"),
        "pages": f"{metadata.get('page_start')}-{metadata.get('page_end')}",
        "text": row["page_content"],
    }


def _generate(
    question: str,
    entries: list[ContextEntry],
    live: bool,
    *,
    lesson_id: str = BUILD_LESSON_ID,
    lesson_cap_usd: float = BUILD_CAP_USD,
) -> dict[str, Any]:
    """Una respuesta del generador; como el capstone del curso 03, hasta 3 intentos.

    Solo se reintenta una respuesta que no se puede parsear (JSON inválido o truncado
    por el tope de salida). Cada intento es una llamada independiente (la repetición
    entra en la clave de caché). Si los tres fallan, el output es el fallo real
    `generation_failed`, sin respuesta. Las citas inválidas no se reintentan: quedan
    en el output como fallo visible, igual que en la calibración v2.
    """
    system, user = generation_messages(question, entries)
    rejected: list[dict[str, Any]] = []
    response = None
    for attempt in range(1, MAX_GENERATION_ATTEMPTS + 1):
        try:
            response = structured_response(
                lesson_id=lesson_id,
                instructions=system,
                user_input=user,
                schema_name="course03_answer",
                schema=ANSWER_SCHEMA,
                max_output_tokens=1024,
                lesson_cap_usd=lesson_cap_usd,
                live=live,
                repetition=attempt,
            )
            break
        except json.JSONDecodeError as exc:
            rejected.append(
                {"attempt": attempt, "error_type": "invalid_or_truncated_json", "error": exc.msg}
            )
    if response is None:
        return {
            "generator_called": True,
            "status": "generation_failed",
            "answer": "",
            "claims": [],
            "citation_report": {
                "valid": False,
                "errors": [f"{len(rejected)} intentos sin JSON válido"],
            },
            "model_id": OPENAI_MODEL,
            "request_hash": None,
            "cache_hit": None,
            "cost_usd": None,
            "attempts": len(rejected),
            "rejected_attempts": rejected,
        }
    payload = response.parsed
    report = validate_citations(payload.get("claims", []), entries)
    result = {
        "generator_called": True,
        "status": payload["status"],
        "answer": payload["answer"],
        "claims": payload.get("claims", []),
        "citation_report": report,
        "model_id": response.model_id,
        "request_hash": response.request_hash,
        "cache_hit": response.cache_hit,
        "cost_usd": response.cost_usd,
        "input_tokens": response.input_tokens,
        "output_tokens": response.output_tokens,
    }
    if rejected:
        result["attempts"] = len(rejected) + 1
        result["rejected_attempts"] = rejected
    return result


def run_northstar(
    query_id: str,
    configuration: str,
    *,
    live: bool,
    lesson_id: str = BUILD_LESSON_ID,
    lesson_cap_usd: float = BUILD_CAP_USD,
) -> dict[str, Any]:
    """El lesson_id solo atribuye llamadas nuevas en el ledger; no entra en la caché."""
    gold = {item["query_id"]: item for item in northstar_gold()}[query_id]
    if configuration == "ns-capstone":
        ranking = _rankings("retrieval-capstone.json")[query_id]
        route_status = ranking["observed_status"]
        hits = ranking["retrieved_chunk_ids"][:3]
    elif configuration == "ns-dense-top1-norouter":
        ranking = _rankings("retrieval-dense.json")[query_id]
        route_status = "answered"
        hits = ranking["retrieved_chunk_ids"][:1]
    else:
        raise ValueError(f"Configuración desconocida: {configuration}")
    passages = [passage_from_chunk(chunk_id) for chunk_id in hits]
    if route_status != "answered":
        output = {
            "generator_called": False,
            "status": route_status,
            "answer": PUBLIC_ABSTENTIONS[route_status],
            "claims": [],
            "citation_report": {"valid": True, "errors": []},
            "model_id": None,
            "request_hash": None,
            "cache_hit": None,
            "cost_usd": 0.0,
        }
        entries: list[ContextEntry] = []
        discarded: list[dict[str, str]] = []
        budget = None
    else:
        if configuration == "ns-capstone":
            budget = max(200, sum(estimate_tokens(item.text) + 50 for item in passages[:2]))
        else:
            budget = max(200, sum(estimate_tokens(item.text) + 50 for item in passages[:1]))
        entries, discarded = build_context(passages, token_budget=budget)
        output = _generate(
            gold["question"], entries, live, lesson_id=lesson_id, lesson_cap_usd=lesson_cap_usd
        )
    return {
        "output_id": f"{configuration}:{query_id}",
        "system": "northstar",
        "configuration": configuration,
        "configuration_description": CONFIGURATIONS[configuration],
        "query_id": query_id,
        "question": gold["question"],
        "category": gold["category"],
        "role": gold["role"],
        "tenant_id": gold["tenant_id"],
        "expected_status": gold["expected_status"],
        "route_status": route_status,
        "retrieved_top": hits,
        "token_budget": budget,
        "context": [
            {
                "ref": entry.ref,
                "span_id": entry.passage.span_id,
                **_chunk_view(entry.passage.chunk_id),
            }
            for entry in entries
        ],
        "discarded": discarded,
        "gold": [_chunk_view(chunk_id) for chunk_id in dict.fromkeys(gold["gold_chunk_ids"])],
        "output": output,
        "prompt_source": "rag-knowledge-base-course@b72f481 src/rag_course/generation/answer.py",
    }


def render_candidate(record: dict[str, Any]) -> str:
    output = record["output"]
    lines = [f"Status: {output['status']}", f"Answer: {output['answer']}"]
    cited = []
    for claim in output.get("claims", []):
        for citation in claim.get("citations", []):
            label = (
                f"{citation.get('ref')} {citation.get('document_id')} rev {citation.get('revision')} "
                f"p.{citation.get('page')}"
            )
            if label not in cited:
                cited.append(label)
    if cited:
        lines.append("Citations: " + "; ".join(cited))
    return "\n".join(lines)


def judge_evidence(record: dict[str, Any]) -> dict[str, Any]:
    return {
        "user": {"role": record["role"], "tenant_id": record["tenant_id"]},
        "context_sent_to_generator": [
            {
                key: item[key]
                for key in (
                    "ref",
                    "document_id",
                    "title",
                    "revision",
                    "document_status",
                    "pages",
                    "text",
                )
            }
            for item in record["context"]
        ],
        "reference_gold_passages": [
            {
                key: item[key]
                for key in ("document_id", "title", "revision", "document_status", "text")
            }
            for item in record["gold"]
        ],
    }


def as_dict(value: Any) -> Any:
    return asdict(value)
