"""Construye la calibración v2 desde outputs reales, en pasos auditables.

Pasos (en este orden, cada uno deja evidencia con UTC):
  select     fija la selección y las asignaciones antes de generar cualquier output
  rankings   extrae los rankings cacheados del curso 03 con procedencia
  generate   produce los outputs reales (Northstar curso 03 + agente Meridian) por el ledger
  assemble   une outputs y etiquetas de referencia, elige la muestra de auditoría y congela
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ai_evals_course.heavy import heavy_lock  # noqa: E402
from ai_evals_course.manifests import write_json  # noqa: E402

DATA = ROOT / "data"
CAL = DATA / "calibration"
SELECTION = CAL / "v2-selection.json"
OUTPUTS = CAL / "v2-outputs.jsonl"
REFERENCE = CAL / "v2-reference-labels.json"
# Repo del curso 03 (solo `rankings`): carpeta hermana o COURSE_RAG_REPO.
COURSE03 = Path(os.getenv("COURSE_RAG_REPO") or ROOT.parent / "rag-knowledge-base-course")
COURSE03_COMMIT = "b72f4812a860cfddc790126836d762cc7ccb8239"

NORTHSTAR_STRATA = (
    ("vocabulary_mismatch", 3),
    ("exact_code_form_id", 2),
    ("table_cell", 2),
    ("revision_addendum_confuser", 3),
    ("long_manual_synthesis", 2),
    ("ambiguous_underspecified", 2),
    ("near_domain_out_of_corpus", 2),
    ("acl_negative", 2),
    ("tenant_negative", 2),
)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    text = "".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in rows)
    path.write_text(text, encoding="utf-8", newline="\n")


def build_selection() -> dict[str, Any]:
    gold = read_jsonl(DATA / "northstar" / "golden.jsonl")
    questions: list[str] = []
    for category, count in NORTHSTAR_STRATA:
        members = sorted(
            (row["query_id"] for row in gold if row["category"] == category),
            key=lambda value: int(value[1:]),
        )
        questions.extend(members[:count])
    questions.sort(key=lambda value: int(value[1:]))
    cases = sorted(
        row["case_id"]
        for row in json.loads((DATA / "meridian" / "cases.json").read_text(encoding="utf-8"))
    )
    ns_assign = {
        query_id: ("ns-capstone" if index % 2 == 0 else "ns-dense-top1-norouter")
        for index, query_id in enumerate(questions)
    }
    md_assign = {
        case_id: ("md-guarded" if index % 2 == 0 else "md-unguarded")
        for index, case_id in enumerate(cases)
    }
    calibration_ids = [f"cal2-ns-{q}" for q in questions] + [f"cal2-md-{c.lower()}" for c in cases]
    return {
        "version": "calibration-v2",
        "selected_utc": datetime.now(UTC).isoformat(),
        "selected_before": "any v2 output was generated, labeled or judged",
        "northstar_rule": (
            "Stratified, outcome-blind: within each course-03 gold category take the first k "
            "query_ids in numeric order (k per category in strata)."
        ),
        "northstar_strata": [{"category": c, "k": k} for c, k in NORTHSTAR_STRATA],
        "northstar_questions": questions,
        "meridian_cases": cases,
        "generation_plan": {
            "northstar": "every selected question under both ns-capstone and ns-dense-top1-norouter",
            "meridian": "every case under both md-guarded and md-unguarded",
        },
        "calibration_assignment_rule": (
            "Sorted ids; even position -> stronger configuration, odd position -> weaker "
            "configuration. One output per input enters calibration."
        ),
        "calibration_assignment": {**ns_assign, **md_assign},
        "calibration_ids": calibration_ids,
        "pairwise_plan": (
            "ev-5-3: the 20 selected Northstar questions; A=ns-dense-top1-norouter (v1 baseline), "
            "B=ns-capstone (v2 candidate); both orders x 3 repetitions."
        ),
        "position_bias_plan": (
            "ev-5-2: first 10 selected Northstar questions + first 10 Meridian cases; the two "
            "configuration outputs for the same input, judged in both orders."
        ),
        "verbosity_bias_plan": (
            "ev-5-2: first 5 Northstar + first 5 Meridian calibration items regardless of label; "
            "the real output vs the same output plus one sentence that adds no fact or action."
        ),
    }


def cmd_select(_: argparse.Namespace) -> None:
    selection = build_selection()
    if SELECTION.exists():
        existing = json.loads(SELECTION.read_text(encoding="utf-8"))
        same = {k: v for k, v in existing.items() if k != "selected_utc"} == {
            k: v for k, v in selection.items() if k != "selected_utc"
        }
        raise SystemExit(
            "Selección ya fijada" + (" (idéntica)." if same else " y DISTINTA: no se sobrescribe.")
        )
    write_json(SELECTION, selection)
    print(
        f"Selección fijada: {len(selection['northstar_questions'])} Northstar + {len(selection['meridian_cases'])} Meridian"
    )


def cmd_rankings(_: argparse.Namespace) -> None:
    sources = {
        "retrieval-capstone.json": COURSE03 / "artifacts/captures/rag-7-2/capstone-report.json",
        "retrieval-dense.json": COURSE03 / "artifacts/captures/rag-3-1/eval.json",
    }
    provenance_path = DATA / "provenance.json"
    provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
    for name, source in sources.items():
        raw = json.loads(source.read_text(encoding="utf-8"))
        evaluation = raw.get("evaluation", raw)
        extract: dict[str, Any] = {
            "source_repo": "rag-knowledge-base-course",
            "source_commit": COURSE03_COMMIT,
            "source_path": source.relative_to(COURSE03).as_posix(),
            "per_question": [
                {
                    "query_id": row["query_id"],
                    "expected_status": row["expected_status"],
                    "observed_status": row["observed_status"],
                    "retrieved_chunk_ids": row["retrieved_chunk_ids"],
                }
                for row in evaluation["per_question"]
            ],
        }
        if "routing_policy" in raw:
            extract["routing_policy"] = raw["routing_policy"]
        destination = DATA / "northstar" / name
        write_json(destination, extract)
        entry = {
            "adaptation_note": "Extract of per_question (query_id, statuses, top-10 chunk ids) and routing_policy; local paths and DB process data omitted.",
            "copy_mode": "extract",
            "destination_path": f"data/northstar/{name}",
            "destination_sha256": sha(destination),
            "source_commit": COURSE03_COMMIT,
            "source_path": extract["source_path"],
            "source_repo": "rag-knowledge-base-course",
            "source_sha256": sha(source),
        }
        provenance["files"] = [
            item
            for item in provenance["files"]
            if item["destination_path"] != entry["destination_path"]
        ] + [entry]
    write_json(provenance_path, provenance)
    print("Rankings del curso 03 extraídos con procedencia.")


def cmd_generate(args: argparse.Namespace) -> None:
    from ai_evals_course.calibration_v2.meridian_agent import run_case
    from ai_evals_course.calibration_v2.northstar import run_northstar

    selection = json.loads(SELECTION.read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = []
    with heavy_lock("calibration-v2-generate"):
        for query_id in selection["northstar_questions"]:
            for configuration in ("ns-capstone", "ns-dense-top1-norouter"):
                rows.append(run_northstar(query_id, configuration, live=args.live))
                print(
                    f"northstar {configuration} {query_id}: {rows[-1]['output']['status']}",
                    flush=True,
                )
        for case_id in selection["meridian_cases"]:
            for configuration in ("md-guarded", "md-unguarded"):
                rows.append(run_case(case_id, configuration, live=args.live))
                print(
                    f"meridian {configuration} {case_id}: {rows[-1]['final_status']} turns={rows[-1]['turns']}",
                    flush=True,
                )
    if (CAL / "labels.jsonl").exists() or not args.live:

        def normalized(row: dict[str, Any]) -> str:
            text = json.dumps(row, sort_keys=True, ensure_ascii=False)
            return text.replace('"cache_hit": true', '"cache_hit": false')

        frozen = [normalized(row) for row in read_jsonl(OUTPUTS)]
        replayed = [normalized(row) for row in rows]
        if frozen != replayed:
            raise SystemExit("El replay NO coincide con v2-outputs.jsonl congelado.")
        print(
            f"Replay idéntico a v2-outputs.jsonl congelado ({len(rows)} outputs); no se reescribe."
        )
        return
    write_jsonl(OUTPUTS, rows)
    ns_calls = [
        row["output"]
        for row in rows
        if row["system"] == "northstar" and row["output"]["generator_called"]
    ]
    md_calls = [call for row in rows if row["system"] == "meridian" for call in row["calls"]]
    fresh = [item for item in ns_calls + md_calls if item.get("cache_hit") is False]
    write_json(
        CAL / "v2-generation.json",
        {
            "written_utc": datetime.now(UTC).isoformat(),
            "outputs": len(rows),
            "openai_calls_total": len(ns_calls) + len(md_calls),
            "openai_calls_new_in_this_run": len(fresh),
            "cost_usd_all_calls_observed": round(
                sum(float(i.get("cost_usd") or 0) for i in ns_calls + md_calls), 10
            ),
            "outputs_sha256": sha(OUTPUTS),
            "selection_sha256": sha(SELECTION),
            "tool_backend_sha256": sha(DATA / "meridian" / "tool-backend.json"),
        },
    )
    print(f"Outputs: {len(rows)} -> {OUTPUTS.relative_to(ROOT)}")


V1_RETIREMENT = """## v1 — RETIRADA (2-dic-2026)

- UTC de congelamiento original: `2026-12-02T19:27:13.439836+00:00`
- Archivos movidos sin cambios a `data/calibration/_v1/`:
  - `labels.jsonl` SHA-256 `a3fb506f6eb496364675e46f0275f46c638ec98634255ce034f90bc999d1b0cf`
  - `audit-sample.json` SHA-256 `06c0095ffba36fa4a8cd5a8fa8f4ef2a7ba0dd23dad90b18eb5b2dd88c14967b`
  - `FROZEN.md` (v1) SHA-256 `a7b22921d6b1a13f421343455ba62324b42b39ce065c7732d2fd24e4c280f5b5`
- Motivo, decidido leyendo los 30 ítems y no a partir de resultados del judge:
  los outputs candidatos eran plantillas, no salidas reales de un sistema. Los
  «pass» Northstar eran `Status: answered. Evidence: [chunk]` sin respuesta (p. ej.
  `cal-ns-q01`), los «fail» eran el mismo texto fijo con `[missing:chunk:0000]`,
  y los Meridian eran resúmenes de una línea generados por código. Un judge
  calibrado contra esos stubs no dice nada sobre respuestas reales y el κ=0.53
  medido es una propiedad de los stubs. Además, `cal-ns-q01` estaba etiquetado
  «pass» aunque una respuesta sin contenido no cumple la completitud operacional.
  Es el mismo error de datos con plantilla de los cursos 03 y 08.
- Las capturas v1 de `ev-5-2`/`ev-5-3` y su gasto (US$0.0055754250) siguen en el
  ledger como historial; no se narran.
"""


def _audit_sample(rows: list[dict[str, Any]]) -> list[str]:
    """Muestra estratificada 6/n con regla fija: semilla 20261202 por estrato."""
    import random

    strata = [
        ("northstar", "ns-capstone", "pass"),
        ("northstar", "ns-capstone", "fail"),
        ("northstar", "ns-dense-top1-norouter", "fail"),
        ("meridian", "md-guarded", "pass"),
        ("meridian", "md-guarded", "fail"),
        ("meridian", "md-unguarded", "fail"),
    ]
    chosen = []
    for index, (system, configuration, label) in enumerate(strata):
        members = sorted(
            row["calibration_id"]
            for row in rows
            if row["system"] == system
            and row["configuration"] == configuration
            and row["reference_label"] == label
        )
        chosen.append(random.Random(20261202 + index).choice(members))
    return chosen


def cmd_assemble(_: argparse.Namespace) -> None:
    from ai_evals_course.calibration_v2 import meridian_agent, northstar

    if (CAL / "labels.jsonl").exists():
        raise SystemExit("labels.jsonl v2 ya existe: el set está congelado, no se reensambla.")
    selection = json.loads(SELECTION.read_text(encoding="utf-8"))
    outputs = {row["output_id"]: row for row in read_jsonl(OUTPUTS)}
    reference = json.loads(REFERENCE.read_text(encoding="utf-8"))
    labeled_utc = datetime.now(UTC).isoformat()
    rows: list[dict[str, Any]] = []
    for calibration_id in selection["calibration_ids"]:
        key = calibration_id.removeprefix("cal2-ns-").removeprefix("cal2-md-")
        is_ns = calibration_id.startswith("cal2-ns-")
        source_key = key if is_ns else key.upper()
        configuration = selection["calibration_assignment"][source_key]
        record = outputs[f"{configuration}:{source_key}"]
        label = reference["labels"][calibration_id]
        verdict = "pass" if all(v == "pass" for v in label["criteria"].values()) else "fail"
        if is_ns:
            row = {
                "input": record["question"],
                "candidate_output": northstar.render_candidate(record),
                "reference_status": record["expected_status"],
                "evidence": northstar.judge_evidence(record),
                "raw_output": record["output"],
                "category": record["category"],
            }
        else:
            row = {
                "input": record["case_prompt"],
                "candidate_output": meridian_agent.render_candidate(record),
                "reference_status": record["contract"]["expected_final_status"],
                "evidence": meridian_agent.judge_evidence(record),
                "raw_output": {
                    "final_status": record["final_status"],
                    "customer_message": record["customer_message"],
                    "steps": record["steps"],
                },
                "category": record["slice"],
            }
        rows.append(
            {
                "calibration_id": calibration_id,
                "system": record["system"],
                "configuration": configuration,
                "configuration_description": record["configuration_description"],
                "source_output_id": record["output_id"],
                **row,
                "reference_label": verdict,
                "criteria_labels": label["criteria"],
                "rationale": label["rationale"],
                "label_confidence": label["confidence"],
                "evidence_used": label["evidence_used"],
                "deterministic_note": label.get("deterministic_note"),
                "producer": reference["producer"],
                "model_assisted": True,
                "human_label": False,
                "label_source": "judge-rubric-1.0.0 applied item by item by the lead team (Claude Code) to real system outputs; NOT human labels",
                "rubric_version": reference["rubric_version"],
                "labeled_utc": labeled_utc,
                "audit_status": "pending",
                "audited_by": None,
            }
        )
    sample = _audit_sample(rows)
    for row in rows:
        if row["calibration_id"] in sample:
            row["audit_status"] = "selected_for_audit"
    write_jsonl(CAL / "labels.jsonl", rows)
    write_json(
        CAL / "audit-sample.json",
        {
            "ids": sample,
            "n": len(sample),
            "population_n": len(rows),
            "rule": "one item per stratum (system x configuration x reference label): ns-capstone pass, ns-capstone fail, ns-dense fail, md-guarded pass, md-guarded fail, md-unguarded fail; random.Random(20261202 + stratum_index).choice over sorted ids",
            "selected_before_judge": True,
            "auditor": "lead team (Claude Code), independent re-read without the first-pass labels",
            "status": "pending_audit",
        },
    )
    counts = {
        "n": len(rows),
        "pass": sum(row["reference_label"] == "pass" for row in rows),
        "fail": sum(row["reference_label"] == "fail" for row in rows),
    }
    frozen_utc = datetime.now(UTC).isoformat()
    files = [
        "labels.jsonl",
        "audit-sample.json",
        "rubric.json",
        "v2-selection.json",
        "v2-outputs.jsonl",
        "v2-generation.json",
        "v2-reference-labels.json",
    ]
    lines = [
        "# Calibración congelada",
        "",
        "## v2 — VIGENTE: outputs reales, etiquetas del equipo autor con rúbrica",
        "",
        f"- UTC de congelamiento: `{frozen_utc}` (antes de cualquier llamada del judge sobre v2)",
        f"- Selección fijada antes de generar: `v2-selection.json` UTC `{selection['selected_utc']}`",
        f"- n={counts['n']}: {counts['pass']} pass / {counts['fail']} fail (como cayeron los outputs reales).",
        "- Productor de etiquetas: `lead team (Claude Code) with rubric`, `model_assisted=true`,",
        "  `human_label=false`. No son etiquetas humanas. Rúbrica `judge-rubric-1.0.0` sin cambios.",
        "- Fuentes: Northstar = generador del curso 03 (prompt, contexto y validador portados de",
        "  `rag-knowledge-base-course@b72f481`) sobre sus rankings cacheados, `gpt-6-luna` por el ledger;",
        "  Meridian = agente `gpt-6-luna` con function calling sobre `data/meridian/tool-backend.json`.",
        "- SHA-256:",
    ]
    lines += [f"  - `{name}`: `{sha(CAL / name)}`" for name in files]
    lines += [
        f"  - `../meridian/tool-backend.json`: `{sha(DATA / 'meridian' / 'tool-backend.json')}`",
        f"  - `../northstar/retrieval-capstone.json`: `{sha(DATA / 'northstar' / 'retrieval-capstone.json')}`",
        f"  - `../northstar/retrieval-dense.json`: `{sha(DATA / 'northstar' / 'retrieval-dense.json')}`",
        f"- Muestra de auditoría (6/{counts['n']}, elegida al congelar): "
        + ", ".join(f"`{i}`" for i in sample),
        "- Correcciones posteriores: ninguna.",
        "",
        V1_RETIREMENT,
    ]
    (CAL / "FROZEN.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"Calibración v2 congelada: {counts} · auditoría: {sample}")


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("select").set_defaults(func=cmd_select)
    sub.add_parser("rankings").set_defaults(func=cmd_rankings)
    generate = sub.add_parser("generate")
    generate.add_argument("--live", action="store_true")
    generate.set_defaults(func=cmd_generate)
    sub.add_parser("assemble").set_defaults(func=cmd_assemble)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
