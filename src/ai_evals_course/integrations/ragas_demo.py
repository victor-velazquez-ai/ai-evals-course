"""RAGAS 0.4.4 Collections API con Responses y embeddings bajo ledger."""

from __future__ import annotations

import asyncio
from typing import Any, TypeVar

from pydantic import BaseModel
from ragas.embeddings.base import BaseRagasEmbedding
from ragas.llms.base import InstructorBaseRagasLLM
from ragas.metrics.collections import AnswerRelevancy, ContextPrecision, ContextRecall, Faithfulness

from ..adapters.northstar import replay_northstar
from ..data import northstar_chunks, northstar_gold
from ..ledger import OpenAILedger
from ..openai_client import budgeted_embedding, structured_response

ModelT = TypeVar("ModelT", bound=BaseModel)


class LedgerRagasLLM(InstructorBaseRagasLLM):
    """Adaptador mínimo: conserva los Pydantic models que RAGAS solicita."""

    def __init__(self, live: bool):
        self.live = live
        self.responses = []

    def generate(self, prompt: str, response_model: type[ModelT]) -> ModelT:
        response = structured_response(
            lesson_id="ev-6-1",
            instructions="Execute the evaluation instruction exactly. Return only the requested schema.",
            user_input=prompt,
            schema_name="ragas_" + response_model.__name__.lower(),
            schema=response_model.model_json_schema(),
            max_output_tokens=2048,
            lesson_cap_usd=0.18,
            live=self.live,
        )
        self.responses.append(response)
        return response_model.model_validate(response.parsed)

    async def agenerate(self, prompt: str, response_model: type[ModelT]) -> ModelT:
        return await asyncio.to_thread(self.generate, prompt, response_model)


class LedgerRagasEmbedding(BaseRagasEmbedding):
    def __init__(self, live: bool):
        super().__init__()
        self.live = live
        self.responses = []

    def embed_text(self, text: str, **kwargs: Any) -> list[float]:
        _ = kwargs
        response = budgeted_embedding(text, live=self.live)
        self.responses.append(response)
        return response.vector

    async def aembed_text(self, text: str, **kwargs: Any) -> list[float]:
        return await asyncio.to_thread(self.embed_text, text, **kwargs)


def _inputs() -> list[dict[str, Any]]:
    selected = ["q01", "q03", "q11", "q17", "q23", "q29", "q34", "q38"]
    gold = {item["query_id"]: item for item in northstar_gold()}
    replay = {item["query_id"]: item for item in replay_northstar("v2")}
    chunks = northstar_chunks()
    rows = []
    for query_id in selected:
        item = gold[query_id]
        observed = replay[query_id]
        reference_chunks = [chunks[value]["page_content"] for value in item["gold_chunk_ids"]]
        contexts = [chunks[value]["page_content"] for value in observed["retrieved_context_ids"]]
        rows.append(
            {
                "query_id": query_id,
                "user_input": item["question"],
                "reference": "\n\n".join(reference_chunks),
                "response": observed["answer"],
                "retrieved_contexts": contexts,
            }
        )
    return rows


async def _score(live: bool) -> dict[str, Any]:
    llm = LedgerRagasLLM(live)
    embeddings = LedgerRagasEmbedding(live)
    metrics = {
        "ContextPrecision": ContextPrecision(llm=llm),
        "ContextRecall": ContextRecall(llm=llm),
        "Faithfulness": Faithfulness(llm=llm),
        "AnswerRelevancy": AnswerRelevancy(llm=llm, embeddings=embeddings),
    }
    rows = []
    for item in _inputs():
        values = {}
        values["ContextPrecision"] = (
            await metrics["ContextPrecision"].ascore(
                user_input=item["user_input"],
                reference=item["reference"],
                retrieved_contexts=item["retrieved_contexts"],
            )
        ).to_dict()
        values["ContextRecall"] = (
            await metrics["ContextRecall"].ascore(
                user_input=item["user_input"],
                reference=item["reference"],
                retrieved_contexts=item["retrieved_contexts"],
            )
        ).to_dict()
        values["Faithfulness"] = (
            await metrics["Faithfulness"].ascore(
                user_input=item["user_input"],
                response=item["response"],
                retrieved_contexts=item["retrieved_contexts"],
            )
        ).to_dict()
        values["AnswerRelevancy"] = (
            await metrics["AnswerRelevancy"].ascore(
                user_input=item["user_input"], response=item["response"]
            )
        ).to_dict()
        rows.append({"query_id": item["query_id"], "metrics": values})
    # Costo de esta captura: cada request único que usó, según su respuesta registrada
    # (en replay la caché conserva el costo observado de la llamada original).
    unique: dict[str, float] = {}
    for item in llm.responses + embeddings.responses:
        unique[item.request_hash] = float(item.cost_usd or 0)
    ledger = OpenAILedger().snapshot()
    used = set(unique)
    calls = [item for item in ledger["calls"] if item.get("request_hash") in used]
    return {
        "framework": "ragas",
        "version": "0.4.4",
        "api": "ragas.metrics.collections",
        "n": len(rows),
        "inputs": _inputs(),
        "rows": rows,
        "llm_calls": len(llm.responses),
        "embedding_calls": len(embeddings.responses),
        "cost_usd": round(sum(unique.values()), 10),
        "unique_requests": len(unique),
        "ledger_calls_for_these_requests": len(calls),
        "request_hashes": [item.request_hash for item in llm.responses],
        "embedding_request_hashes": [item.request_hash for item in embeddings.responses],
        "cache_hits": sum(item.cache_hit for item in llm.responses),
        "model_ids_returned": sorted({item.model_id for item in llm.responses}),
    }


def run_ragas(live: bool) -> dict[str, Any]:
    return asyncio.run(_score(live))
