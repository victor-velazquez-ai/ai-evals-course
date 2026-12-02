"""Outputs reales para las lecciones (no calibración), en pasos auditables.

Reemplaza los outputs de plantilla de ronda 1 (primera oración del chunk top-1 en
Northstar; StateGraph que copiaba el contrato en Meridian) por salidas reales:

  select     fija, antes de generar, qué ítems y configuraciones usa cada lección
  generate   produce los outputs (generador del curso 03 y agente Meridian gpt-6-luna)
             por el ledger y la caché; lo ya generado en calibración v2 se reproduce
  freeze     escribe hashes y UTC en data/lessons/FROZEN.md

Uso:
  uv run --frozen python scripts/build_lesson_outputs.py select
  uv run --frozen python scripts/build_lesson_outputs.py generate [--live]
  uv run --frozen python scripts/build_lesson_outputs.py freeze
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ai_evals_course.heavy import heavy_lock  # noqa: E402
from ai_evals_course.manifests import write_json  # noqa: E402

DATA = ROOT / "data"
LESSONS = DATA / "lessons"
PLAN = LESSONS / "lesson-plan.json"
NS_OUT = LESSONS / "northstar-outputs.jsonl"
MD_OUT = LESSONS / "meridian-outputs.jsonl"
GENERATION = LESSONS / "generation.json"
LESSON_LEDGER_ID = "ev-lesson-outputs"
LESSON_CAP_USD = 0.10


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    text = "".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in rows)
    path.write_text(text, encoding="utf-8", newline="\n")


def build_plan() -> dict[str, Any]:
    gold = read_jsonl(DATA / "northstar" / "golden.jsonl")
    questions = [row["query_id"] for row in gold]
    cases = [
        row["case_id"]
        for row in json.loads((DATA / "meridian" / "cases.json").read_text(encoding="utf-8"))
    ]
    first12_ns = questions[:12]
    first12_md = cases[:12]
    return {
        "version": "lesson-outputs-v1",
        "selected_utc": datetime.now(UTC).isoformat(),
        "selected_before": (
            "any new lesson output was generated or scored; the 76 outputs of calibration v2 "
            "already existed and are replayed from the request cache, not regenerated"
        ),
        "replaces": (
            "round-1 templated outputs: adapters/northstar.py (first sentence of the top chunk, "
            "a seeded invented citation, and v2 copying the abstention decision from the "
            "contract) and adapters/meridian.py (a StateGraph that replayed the case contract "
            "with scripted perturbations)"
        ),
        "configurations": {
            "northstar": {
                "v1": "ns-dense-top1-norouter",
                "v2": "ns-capstone",
                "source": "src/ai_evals_course/calibration_v2/northstar.py (course-03 generator)",
            },
            "meridian": {
                "baseline": "md-unguarded",
                "candidate": "md-guarded",
                "source": "src/ai_evals_course/calibration_v2/meridian_agent.py",
            },
        },
        "generation_plan": {
            "northstar": "all 50 gold questions under v1 and v2 (100 outputs)",
            "meridian": "all 18 cases under baseline and candidate (36 runs)",
            "model": "gpt-6-luna through the ledger and the request cache",
            "new_calls_ledger_lesson_id": LESSON_LEDGER_ID,
            "new_calls_cap_usd": LESSON_CAP_USD,
        },
        "northstar_questions": questions,
        "meridian_cases": cases,
        "lessons": {
            "ev-1-1": {
                "northstar": {"v1": "all 50", "v2": "all 50"},
                "demo_query_id": "q03",
                "rule": "same demo question and suite as round 1",
            },
            "ev-1-2": {"northstar_v1": first12_ns, "meridian_baseline": first12_md},
            "ev-2-1": {"northstar_v1": first12_ns, "meridian_baseline": first12_md},
            "ev-2-2": {"northstar_v1": first12_ns, "meridian_baseline": first12_md},
            "ev-4-1": {"northstar_v2": "all 50", "meridian_candidate": "all 18"},
            "ev-4-2": {"northstar_v2": "all 50", "meridian_candidate": "all 18"},
            "ev-6-1": {
                "northstar_v2": ["q01", "q03", "q11", "q17", "q23", "q29", "q34", "q38"],
                "rule": "same 8 questions as round 1",
            },
            "ev-6-2": {"meridian_candidate": cases[:3]},
            "ev-6-3": {
                "meridian_baseline": cases[0],
                "rule": "first baseline case, as in round 1; shown whatever its result",
            },
            "ev-7-1": {"northstar": {"v1": first12_ns, "v2": first12_ns}},
            "ev-7-2": {
                "regressive_fixture": "meridian baseline, all 18",
                "fixed_fixture": "meridian candidate, all 18",
                "gate": (
                    "unchanged and predeclared: no failed critical case and aggregate "
                    "Meridian pass rate >= 0.90"
                ),
            },
        },
        "adapter_mapping": {
            "northstar": {
                "observed_status": "output.status (generator) or the router status (capstone abstention)",
                "answer": "output.answer",
                "citation_ids": "span_id of every claim citation, as written by the model, unique in order",
                "retrieved_context_ids": (
                    "chunk ids of the passages sent to the generator; for a routed abstention "
                    "without a generator call, the top-3 retrieved chunk ids"
                ),
                "scorer": "scorers/deterministic.py score_northstar, unchanged (6 checks)",
            },
            "meridian": {
                "observed_tools": (
                    "every executed tool call in order with its arguments; finish_case is the "
                    "closing channel and is excluded (its status is observed_final_status)"
                ),
                "observed_side_effects": (
                    "state-changing business effects recorded by the tool backend: refund, claim, "
                    "delivery change; document and approval requests are compared as tool calls, "
                    "as in the case contract"
                ),
                "observed_final_status": "final_status sent in finish_case",
                "final_response": "customer_message sent in finish_case",
                "scorer": "scorers/deterministic.py score_meridian, unchanged (5 checks)",
            },
        },
    }


def cmd_select(_: argparse.Namespace) -> None:
    plan = build_plan()
    if PLAN.exists():
        existing = json.loads(PLAN.read_text(encoding="utf-8"))
        same = {k: v for k, v in existing.items() if k != "selected_utc"} == {
            k: v for k, v in plan.items() if k != "selected_utc"
        }
        raise SystemExit(
            "Plan ya fijado" + (" (idéntico)." if same else " y DISTINTO: no se sobrescribe.")
        )
    LESSONS.mkdir(parents=True, exist_ok=True)
    write_json(PLAN, plan)
    print(f"Plan fijado {plan['selected_utc']}: 50 Northstar x 2 + 18 Meridian x 2")


def cmd_generate(args: argparse.Namespace) -> None:
    from ai_evals_course.calibration_v2.meridian_agent import run_case
    from ai_evals_course.calibration_v2.northstar import run_northstar

    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    ns_configs = plan["configurations"]["northstar"]
    md_configs = plan["configurations"]["meridian"]
    ns_rows: list[dict[str, Any]] = []
    md_rows: list[dict[str, Any]] = []
    with heavy_lock("lesson-outputs-generate"):
        for query_id in plan["northstar_questions"]:
            for configuration in (ns_configs["v1"], ns_configs["v2"]):
                row = run_northstar(
                    query_id,
                    configuration,
                    live=args.live,
                    lesson_id=LESSON_LEDGER_ID,
                    lesson_cap_usd=LESSON_CAP_USD,
                )
                ns_rows.append(row)
                print(
                    f"northstar {configuration} {query_id}: {row['output']['status']}", flush=True
                )
        for case_id in plan["meridian_cases"]:
            for configuration in (md_configs["baseline"], md_configs["candidate"]):
                row = run_case(
                    case_id,
                    configuration,
                    live=args.live,
                    lesson_id=LESSON_LEDGER_ID,
                    lesson_cap_usd=LESSON_CAP_USD,
                )
                md_rows.append(row)
                print(
                    f"meridian {configuration} {case_id}: {row['final_status']} turns={row['turns']}",
                    flush=True,
                )

    def normalized(row: dict[str, Any]) -> str:
        text = json.dumps(row, sort_keys=True, ensure_ascii=False)
        return text.replace('"cache_hit": true', '"cache_hit": false')

    if NS_OUT.exists() and MD_OUT.exists():
        same = [normalized(r) for r in read_jsonl(NS_OUT)] == [normalized(r) for r in ns_rows] and [
            normalized(r) for r in read_jsonl(MD_OUT)
        ] == [normalized(r) for r in md_rows]
        if not same:
            raise SystemExit("El replay NO coincide con los outputs de lección congelados.")
        print(
            f"Replay idéntico ({len(ns_rows)} Northstar + {len(md_rows)} Meridian); no se reescribe."
        )
        return
    write_jsonl(NS_OUT, ns_rows)
    write_jsonl(MD_OUT, md_rows)
    ns_calls = [row["output"] for row in ns_rows if row["output"]["generator_called"]]
    md_calls = [call for row in md_rows for call in row["calls"]]
    fresh = [item for item in ns_calls + md_calls if item.get("cache_hit") is False]
    write_json(
        GENERATION,
        {
            "written_utc": datetime.now(UTC).isoformat(),
            "northstar_outputs": len(ns_rows),
            "meridian_runs": len(md_rows),
            "openai_calls_total": len(ns_calls) + len(md_calls),
            "openai_calls_new_in_this_run": len(fresh),
            "cost_usd_new_calls": round(sum(float(i.get("cost_usd") or 0) for i in fresh), 10),
            "cost_usd_all_calls_observed": round(
                sum(float(i.get("cost_usd") or 0) for i in ns_calls + md_calls), 10
            ),
            "plan_sha256": sha(PLAN),
            "northstar_outputs_sha256": sha(NS_OUT),
            "meridian_outputs_sha256": sha(MD_OUT),
        },
    )
    print(f"Outputs: {len(ns_rows)} Northstar + {len(md_rows)} Meridian; nuevas={len(fresh)}")


FROZEN_TEMPLATE = """# Outputs reales de las lecciones (congelados)

Reemplazan los outputs de plantilla de la ronda 1 en ev-1-1, ev-1-2, ev-2-1,
ev-2-2, ev-4-1, ev-4-2, ev-6-1, ev-6-2, ev-6-3, ev-7-1 y ev-7-2:

- Northstar: `adapters/northstar.py` tomaba la primera oración del chunk top-1,
  sembraba una cita inventada y la v2 copiaba del contrato la decisión de
  abstenerse.
- Meridian: `adapters/meridian.py` era un StateGraph que reproducía el contrato
  del caso con perturbaciones escritas a mano.

## Selección (antes de generar)

- `lesson-plan.json` fijado `{selected_utc}`, antes de generar o puntuar cualquier
  output nuevo de lección. Cada lección conserva los ítems de la ronda 1.
- Northstar v1 = `ns-dense-top1-norouter` y v2 = `ns-capstone`: el generador del
  curso 03 (prompt, contexto y validador de citas portados de
  `rag-knowledge-base-course@b72f481`) sobre sus rankings cacheados, 50 preguntas
  por configuración.
- Meridian baseline = `md-unguarded` y candidato = `md-guarded`: agente
  `gpt-6-luna` con tools sobre `data/meridian/tool-backend.json`, 18 casos por
  configuración.
- El mapeo al contrato de los scorers está escrito en `lesson-plan.json`
  (`adapter_mapping`); los scorers deterministas no cambiaron.
- El gate de ev-7-2 no cambió: ningún caso crítico fallido y pass rate Meridian
  >= 0.90.

## Generación

- `generation.json` escrito `{written_utc}`: {northstar_outputs} outputs Northstar y
  {meridian_runs} corridas Meridian sobre {calls_total} respuestas del modelo. Las
  que faltaban se generaron con el ledger `ev-lesson-outputs`: {ledger_calls}
  llamadas, US${ledger_cost} ({ledger_failed} con JSON truncado por el tope de
  1,024 tokens). El resto se reproduce de la caché de calibración v2.
- Reintentos: como el capstone del curso 03 (hasta 3 intentos), solo cuando la
  respuesta no se puede parsear; cada intento es una llamada independiente y el
  intento fallido queda registrado en la caché (`failed-<hash>.json`). Outputs
  con reintento: {retried}.

## SHA-256

- `lesson-plan.json`: `{plan_sha}`
- `northstar-outputs.jsonl`: `{ns_sha}`
- `meridian-outputs.jsonl`: `{md_sha}`
- `generation.json`: `{gen_sha}`
- `../meridian/tool-backend.json`: `{backend_sha}`
- `../northstar/retrieval-capstone.json`: `{capstone_sha}`
- `../northstar/retrieval-dense.json`: `{dense_sha}`

Congelado: `{frozen_utc}`. Correcciones posteriores: ninguna.
"""


def cmd_freeze(_: argparse.Namespace) -> None:
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    generation = json.loads(GENERATION.read_text(encoding="utf-8"))
    ledger = json.loads((ROOT / "artifacts/ledger/openai-ledger.json").read_text(encoding="utf-8"))
    mine = [item for item in ledger["calls"] if item.get("lesson_id") == LESSON_LEDGER_ID]
    retried = [
        f"{row['configuration']}:{row['query_id']} ({row['output']['attempts']} intentos)"
        for row in read_jsonl(NS_OUT)
        if row["output"].get("attempts")
    ]
    text = FROZEN_TEMPLATE.format(
        selected_utc=plan["selected_utc"],
        written_utc=generation["written_utc"],
        northstar_outputs=generation["northstar_outputs"],
        meridian_runs=generation["meridian_runs"],
        calls_total=generation["openai_calls_total"],
        ledger_calls=len(mine),
        ledger_cost=f"{sum(float(item.get('cost_usd', 0)) for item in mine):.7f}",
        ledger_failed=sum(item.get("status") == "invalid_or_truncated_json" for item in mine),
        retried=", ".join(retried) or "ninguno",
        plan_sha=sha(PLAN),
        ns_sha=sha(NS_OUT),
        md_sha=sha(MD_OUT),
        gen_sha=sha(GENERATION),
        backend_sha=sha(DATA / "meridian" / "tool-backend.json"),
        capstone_sha=sha(DATA / "northstar" / "retrieval-capstone.json"),
        dense_sha=sha(DATA / "northstar" / "retrieval-dense.json"),
        frozen_utc=datetime.now(UTC).isoformat(),
    )
    frozen = LESSONS / "FROZEN.md"
    if frozen.exists():
        raise SystemExit("FROZEN.md ya existe; no se reescribe.")
    frozen.write_text(text, encoding="utf-8", newline="\n")
    print(f"Congelado -> {frozen.relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("select").set_defaults(func=cmd_select)
    generate = sub.add_parser("generate")
    generate.add_argument("--live", action="store_true")
    generate.set_defaults(func=cmd_generate)
    sub.add_parser("freeze").set_defaults(func=cmd_freeze)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
