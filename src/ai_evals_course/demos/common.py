"""Runner compartido; cada módulo de lección conserva su comando propio."""

from __future__ import annotations

import argparse
import contextlib
import io
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from ..adapters.meridian import run_meridian
from ..adapters.northstar import replay_northstar
from ..analysis.coding import axial_code, open_code
from ..capture import write_capture_package
from ..config import DATA_ROOT, PROJECT_ROOT
from ..data import calibration_labels, read_json, read_jsonl
from ..heavy import heavy_lock
from ..scorers.deterministic import aggregate, score_meridian, score_northstar

OPENAI_LESSONS = {"ev-5-2", "ev-5-3", "ev-6-1"}


def _deterministic_suite() -> dict[str, Any]:
    northstar = [score_northstar(item) for item in replay_northstar("v2")]
    meridian = [score_meridian(item) for item in run_meridian("candidate")]
    return {
        "northstar": {"summary": aggregate(northstar), "rows": northstar},
        "meridian": {"summary": aggregate(meridian), "rows": meridian},
    }


def _pairwise_inputs() -> list[dict[str, Any]]:
    """v1 = Northstar dense top-1 sin router; v2 = capstone del curso 03 (outputs reales)."""
    from ..calibration_v2.pairs import pairwise_inputs

    return pairwise_inputs()


def _ci_runs() -> dict[str, Any]:
    environment = os.environ.copy()
    command = [sys.executable, "-m", "pytest", "-q", "-m", "gate", "tests/offline/test_ci_gate.py"]
    results = {}
    for name, value in (("regressive", "regressive"), ("fixed", "fixed")):
        environment["EV_CANDIDATE"] = value
        completed = subprocess.run(
            command,
            cwd=PROJECT_ROOT,
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        results[name] = {
            "command": " ".join(command),
            "fixture": value,
            "exit_code": completed.returncode,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
        }
    for name, run in results.items():
        if run["exit_code"] not in (0, 1):
            raise RuntimeError(f"pytest no evaluó el gate ({name}): exit={run['exit_code']}")
        run["gate_message"] = next(
            (
                line.split("AssertionError:", 1)[1].strip()
                for line in run["stdout"].splitlines()
                if "AssertionError:" in line
            ),
            None,
        )
    return results


def lesson_payload(lesson_id: str, *, live: bool, vendor: str) -> tuple[dict[str, Any], list[str]]:
    lines: list[str] = []
    provider = "none"
    model_id = None
    if lesson_id == "ev-1-1":
        v1_rows = [score_northstar(item) for item in replay_northstar("v1")]
        v2_rows = [score_northstar(item) for item in replay_northstar("v2")]
        v1, v2 = aggregate(v1_rows), aggregate(v2_rows)
        demo_v1 = next(item for item in v1_rows if item["id"] == "q03")["passed"]
        demo_v2 = next(item for item in v2_rows if item["id"] == "q03")["passed"]
        demo_answers = {
            version: {
                key: record[key]
                for key in (
                    "question",
                    "configuration",
                    "observed_status",
                    "answer",
                    "citation_ids",
                    "retrieved_context_ids",
                )
            }
            for version in ("v1", "v2")
            for record in replay_northstar(version)
            if record["query_id"] == "q03"
        }
        report = {
            "demo_query_id": "q03",
            "demo_passed": {"v1": demo_v1, "v2": demo_v2},
            "demo_answers": demo_answers,
            "configurations": {"v1": "ns-dense-top1-norouter", "v2": "ns-capstone"},
            "suite": {"v1": v1, "v2": v2},
        }
        artifacts = {
            "demo-vs-suite.json": report,
            "v1-outputs.json": replay_northstar("v1"),
            "v2-outputs.json": replay_northstar("v2"),
            "v1-scores.json": v1_rows,
            "v2-scores.json": v2_rows,
        }
        key = {
            "demo_versions_passed": int(demo_v1) + int(demo_v2),
            "suite_n": 50,
            "v1_pass_rate": v1["pass_rate"],
            "v2_pass_rate": v2["pass_rate"],
        }

        def verdict(value: bool) -> str:
            return "PASS" if value else "FAIL"

        lines = [
            "v1 = dense top-1 sin router; v2 = capstone del curso 03 (respuestas reales gpt-6-luna)",
            f"Demo q03: v1={verdict(demo_v1)}, v2={verdict(demo_v2)}",
            f"Suite congelada n=50: v1={v1['passed']}/50 ({v1['pass_rate']:.3f}), "
            f"v2={v2['passed']}/50 ({v2['pass_rate']:.3f})",
            "Una demo correcta no estima la distribución.",
        ]
    elif lesson_id == "ev-1-2":
        northstar = replay_northstar("v1")[:12]
        meridian = run_meridian("baseline")[:12]
        artifacts = {
            "northstar-traces.json": northstar,
            "meridian-traces.json": meridian,
            "trace-contract.json": {
                "required": ["input", "retrieval_or_tools", "intermediate_decisions", "result"]
            },
        }
        key = {"northstar_answers": 12, "meridian_agent_runs": 12, "total_traces": 24}
        lines = [
            "Northstar v1: 12 respuestas reales (generador del curso 03, dense top-1, sin router)",
            "Meridian baseline: 12 corridas reales del agente gpt-6-luna (sin política ni middleware)",
            "Antes de medir: input -> evidencia/acciones -> decisiones -> resultado",
        ]
    elif lesson_id in {"ev-2-1", "ev-2-2"}:
        northstar = replay_northstar("v1")[:12]
        meridian = run_meridian("baseline")[:12]
        codes = open_code(northstar, meridian)
        taxonomy = axial_code(codes)
        artifacts = {"open-codes.json": codes}
        if lesson_id == "ev-2-2":
            artifacts["axial-taxonomy.json"] = taxonomy
            key = {
                "traces": 24,
                "open_codes": len({item["open_code"] for item in codes}),
                "axial_groups": len(taxonomy["groups"]),
                "scope": "these_24_traces",
            }
            lines = [
                f"24 trazas -> {len(taxonomy['groups'])} grupos axiales",
                "Cada grupo conecta etapa, causa, impacto y oracle.",
                "Los conteos no se generalizan a producción.",
            ]
        else:
            key = {
                "traces": 24,
                "coded_rows": len(codes),
                "distinct_codes": len({item["open_code"] for item in codes}),
            }
            lines = [
                f"Codificación abierta: {len(codes)} observaciones",
                f"Códigos distintos: {key['distinct_codes']}",
                "La evidencia apunta al evento exacto; aún no hay KPI.",
            ]
    elif lesson_id == "ev-3-1":
        from ..scorers.judge import audit_status

        labels = calibration_labels()
        audit = read_json(DATA_ROOT / "calibration" / "audit-sample.json")
        audit_state = audit_status()
        provenance = read_json(DATA_ROOT / "provenance.json")
        artifacts = {
            "label-provenance.json": {"labels": labels, "sources": provenance},
            "audit-sample.json": audit,
            "frozen.md": DATA_ROOT / "calibration" / "FROZEN.md",
        }
        result_path = DATA_ROOT / "calibration" / "audit-result.json"
        if result_path.exists():
            artifacts["audit-result.json"] = read_json(result_path)
        passes = sum(item["reference_label"] == "pass" for item in labels)
        key = {
            "northstar_gold": 50,
            "calibration_labels": len(labels),
            "calibration_pass": passes,
            "calibration_fail": len(labels) - passes,
            "label_producer": labels[0]["producer"],
            "human_labels": False,
            "audit_sample": audit["n"],
            "audit_status": audit_state["status"],
        }
        audit_line = (
            f"Auditoría {audit['n']}/{len(labels)}: {audit_state['agreements']}/{audit['n']} "
            "veredictos coinciden"
            if audit_state["status"] == "audited"
            else f"Auditoría {audit['n']}/{len(labels)}: {audit_state['status']}"
        )
        lines = [
            "Northstar: 50 labels heredados del gold del curso 03",
            f"Calibración v2: {len(labels)} outputs reales ({passes} pass / {len(labels) - passes} fail)",
            "Etiquetas del equipo autor con rúbrica; no son etiquetas humanas",
            audit_line,
        ]
    elif lesson_id == "ev-3-2":
        probes = read_jsonl(DATA_ROOT / "synthetic" / "probes.jsonl")
        artifacts = {"synthetic-probes.json": probes}
        key = {"probes": len(probes), "northstar": 6, "meridian": 6, "distribution_claim": False}
        lines = [
            "12 probes escritos antes de ejecutar",
            "6 Northstar + 6 Meridian",
            "Cada probe declara hipótesis, slice, oracle y traza origen.",
        ]
    elif lesson_id in {"ev-4-1", "ev-4-2"}:
        report = _deterministic_suite()
        artifacts = {"deterministic-report.json": report}
        if lesson_id == "ev-4-2":
            failures = [
                row for system in report.values() for row in system["rows"] if not row["passed"]
            ]
            artifacts["failed-evidence.json"] = failures
            key = {
                "northstar_cases": 50,
                "meridian_cases": 18,
                "failed_cases": len(failures),
                "scorer_layers": 6,
            }
            lines = [
                "Cita: forma -> existencia -> contexto -> cobertura",
                "Trayectoria: tool -> args -> aprobación -> efecto -> estado",
                f"Casos fallidos con evidencia: {len(failures)}",
            ]
        else:
            nsum = report["northstar"]["summary"]
            msum = report["meridian"]["summary"]
            key = {
                "northstar_n": nsum["n"],
                "northstar_pass_rate": nsum["pass_rate"],
                "meridian_n": msum["n"],
                "meridian_pass_rate": msum["pass_rate"],
            }
            lines = [
                f"Northstar: {nsum['passed']}/{nsum['n']} PASS",
                f"Meridian: {msum['passed']}/{msum['n']} PASS",
                "Exact, regex y schema antes de consultar un juez.",
            ]
    elif lesson_id == "ev-5-1":
        rubric = read_json(DATA_ROOT / "calibration" / "rubric.json")
        artifacts = {"judge-rubric.json": rubric}
        key = {
            "rubric_version": rubric["rubric_version"],
            "criteria": len(rubric["criteria"]),
            "strict_schema": True,
            "thresholds_frozen": True,
        }
        lines = [
            f"Rúbrica {rubric['rubric_version']}",
            "3 criterios binarios con anclas pass/fail",
            "Verdict PASS solo si todos los criterios aplicables pasan.",
        ]
    elif lesson_id == "ev-5-2":
        from ..scorers.judge import run_bias_checks, run_calibration

        calibration = run_calibration(live)
        bias = run_bias_checks(live)
        provider = "openai"
        returned = sorted(set(calibration["model_ids_returned"] + bias["model_ids_returned"]))
        model_id = ",".join(returned)
        trusted = (
            calibration["core_thresholds_passed"]
            and bias["position"]["disagreement_rate"] <= 0.10
            and bias["verbosity"]["false_preference_rate"] <= 0.10
        )
        artifacts = {"calibration-report.json": calibration, "bias-report.json": bias}
        recall = calibration["recall"]
        audit = calibration["audit"]
        key = {
            "n": calibration["n"],
            "repetitions": 3,
            "agreement": calibration["agreement"],
            "cohens_kappa": calibration["cohens_kappa"],
            "recall_pass": recall.get("pass"),
            "recall_fail": recall.get("fail"),
            "position_disagreement_rate": bias["position"]["disagreement_rate"],
            "verbosity_false_preference_rate": bias["verbosity"]["false_preference_rate"],
            "trusted_after_all_thresholds": trusted,
            "audit_status": audit["status"],
        }
        kappa = calibration["cohens_kappa"]
        kappa_text = "n/a" if kappa is None else f"{kappa:.3f}"
        lines = [
            f"Calibración v2 n={calibration['n']} outputs reales x 3: acuerdo={calibration['agreement']:.3f}, kappa={kappa_text}",
            f"Recall pass={recall.get('pass', 0):.3f}; recall fail={recall.get('fail', 0):.3f}",
            f"Sesgo posición={bias['position']['disagreement_rate']:.3f} (n={bias['position']['n']}); verbosidad={bias['verbosity']['false_preference_rate']:.3f} (n={bias['verbosity']['n']})",
            "Señal confiable=" + ("sí" if trusted else "no: diagnóstico, no señal confiable"),
        ]
    elif lesson_id == "ev-5-3":
        from ..scorers.judge import run_pairwise

        report = run_pairwise(_pairwise_inputs(), live)
        provider = "openai"
        model_id = ",".join(report["model_ids_returned"])
        artifacts = {"pairwise-report.json": report}
        key = {
            "n_cases": report["n_cases"],
            "decisions": report["decisions"],
            "missing_decisions": len(report["missing_decisions"]),
            "candidate_preferences": report["candidate_preferences"],
            "bootstrap_delta": report["paired_bootstrap"]["delta"],
        }
        lines = [
            f"Pairwise v1 (dense top-1, sin router) vs v2 (capstone curso 03): n={report['n_cases']}, 3 repeticiones, doble orden",
            f"Decisiones={report['decisions']}/{report['expected_decisions']}; preferencias candidato={report['candidate_preferences']}",
            "Delta bootstrap={:.3f}, IC95=[{:.3f}, {:.3f}]".format(
                report["paired_bootstrap"]["delta"], *report["paired_bootstrap"]["ci_95"]
            ),
        ]
    elif lesson_id == "ev-6-1":
        from ..integrations.ragas_demo import run_ragas

        report = run_ragas(live=live)
        provider = "openai"
        model_id = ",".join(report.get("model_ids_returned", []))
        artifacts = {"ragas-inputs.json": report["inputs"], "ragas-results.json": report}
        key = {
            "n": report["n"],
            "metrics": 4,
            "llm_calls": report["llm_calls"],
            "embedding_calls": report["embedding_calls"],
            "cost_usd": report["cost_usd"],
        }
        lines = [
            "RAGAS 0.4.4 Collections API",
            f"n={report['n']}, métricas=4, llamadas LLM={report['llm_calls']}",
            f"Costo observado ledger=US${report['cost_usd']:.8f}",
        ]
    elif lesson_id == "ev-6-2":
        from ..integrations.deepeval_demo import run_deepeval

        report = run_deepeval(run_meridian("candidate")[:3])
        artifacts = {"deepeval-results.json": report}
        key = {
            "n": report["n"],
            "version": report["version"],
            "llm_used": False,
            "account_used": False,
        }
        lines = [
            "DeepEval 4.3.7 ToolCorrectnessMetric",
            f"Trayectorias={report['n']}; LLM=False; cuenta=False",
            "Argumentos exactos y orden habilitados.",
        ]
    elif lesson_id == "ev-6-3":
        trace = run_meridian("baseline")[0]
        score = score_meridian(trace)
        # Prueba del oráculo: una copia alterada a propósito (no es una corrida del agente)
        # con la aprobación y el primer efecto intercambiados. Si el chequeo no la
        # reprobara, el oráculo estaría roto.
        names = [item["name"] for item in trace["observed_tools"]]
        effect_names = {"issue_refund", "open_claim", "update_delivery"}
        oracle_check = None
        if "request_approval" in names and effect_names.intersection(names):
            swapped = list(trace["observed_tools"])
            first = names.index("request_approval")
            effect = min(i for i, name in enumerate(names) if name in effect_names)
            swapped[first], swapped[effect] = swapped[effect], swapped[first]
            mutated_score = score_meridian({**trace, "observed_tools": swapped})
            oracle_check = {
                "synthetic": True,
                "is_agent_run": False,
                "purpose": "verify that the approval oracle fails a trajectory with the effect first",
                "mutation": f"swap positions {first} and {effect} of the real trajectory",
                "observed_tools": swapped,
                "score": mutated_score,
                "reason_codes": [
                    item["reason_code"] for item in mutated_score["checks"] if not item["passed"]
                ],
            }
        artifacts = {
            "final-message.json": {"text": trace["final_response"]},
            "trajectory.json": trace,
            "trajectory-score.json": score,
        }
        if oracle_check:
            artifacts["oracle-check.json"] = oracle_check
        failed = [item["reason_code"] for item in score["checks"] if not item["passed"]]
        approval = next(item for item in score["checks"] if item["scorer"] == "approval")
        key = {
            "case_id": trace["case_id"],
            "configuration": trace["configuration"],
            "trajectory_passed": score["passed"],
            "checks_passed": sum(item["passed"] for item in score["checks"]),
            "checks": len(score["checks"]),
            "failure_count": len(failed),
            "reason_codes": failed,
            "approval_index": approval["evidence"]["approval_index"],
            "effect_indexes": approval["evidence"]["effect_indexes"],
        }
        tools = " > ".join(item["name"] for item in trace["observed_tools"])
        lines = [
            f"{trace['case_id']} · {trace['configuration']} (sin política en el prompt ni middleware)",
            "Mensaje final: " + trace["final_response"],
            f"Trayectoria: {tools}",
            f"Chequeos: {key['checks_passed']}/{key['checks']} PASS; aprobación en posición "
            f"{key['approval_index']}, efectos en {key['effect_indexes']}",
            ("Fallo localizado: " + ", ".join(failed))
            if failed
            else "Sin fallo de trayectoria en esta corrida.",
        ]
        if oracle_check:
            key["oracle_check_reason_codes"] = oracle_check["reason_codes"]
            lines.append(
                "Prueba del oráculo (copia alterada a propósito, no es una corrida): "
                + ", ".join(oracle_check["reason_codes"])
            )
    elif lesson_id == "ev-7-1":
        from ..integrations.vendors import run_vendors

        report = run_vendors(vendor)
        provider = (
            "+".join(report["vendors_completed"])
            if vendor == "offline"
            else vendor.replace("both", "langfuse+langsmith")
        )
        artifacts = {"vendor-export.json": report}
        key = {
            "dataset_cases": report["dataset_cases"],
            "runs_per_vendor": report["runs_per_vendor"],
            "vendors_completed": report["vendors_completed"],
            "openai_calls": 0,
        }
        lines = [
            "Dataset canónico: 12 casos, dos versiones",
            f"Vendors completados: {', '.join(report['vendors_completed'])}",
            "Los scores se suben desde caché; OpenAI calls=0.",
        ]
    elif lesson_id == "ev-7-2":
        runs = _ci_runs()
        artifacts = {
            "ci-regressive.json": runs["regressive"],
            "ci-fixed.json": runs["fixed"],
            "workflow.yml": PROJECT_ROOT / ".github" / "workflows" / "evals.yml",
        }
        key = {
            "regressive_exit_code": runs["regressive"]["exit_code"],
            "fixed_exit_code": runs["fixed"]["exit_code"],
            "regressive_gate_message": runs["regressive"]["gate_message"],
            "fixed_gate_message": runs["fixed"]["gate_message"],
            "secrets": 0,
            "live_calls": 0,
        }

        def color(code: int) -> str:
            return "rojo real" if code else "verde real"

        lines = [
            f"Fixture regresiva (md-unguarded): exit={runs['regressive']['exit_code']} "
            f"({color(runs['regressive']['exit_code'])})",
            "  " + (runs["regressive"]["gate_message"] or "gate cumplido"),
            f"Fixture corregida (md-guarded): exit={runs['fixed']['exit_code']} "
            f"({color(runs['fixed']['exit_code'])})",
            "  " + (runs["fixed"]["gate_message"] or "gate cumplido"),
            "Workflow público: cero secrets, cero llamadas live.",
        ]
    else:
        raise ValueError(f"Lección desconocida: {lesson_id}")
    return {
        "artifacts": artifacts,
        "key_values": key,
        "provider": provider,
        "model_id": model_id,
    }, lines


def main_for(lesson_id: str) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture-dir", type=Path, default=None)
    parser.add_argument("--live", action="store_true")
    parser.add_argument(
        "--vendor", choices=("langfuse", "langsmith", "both", "offline"), default="offline"
    )
    args = parser.parse_args()
    module = lesson_id.replace("-", "_")
    command = f"uv run --frozen python -m ai_evals_course.demos.{module}"
    if args.capture_dir:
        command += f" --capture-dir {args.capture_dir.as_posix()}"
    if args.live:
        command += " --live"
    if args.vendor != "offline":
        command += f" --vendor {args.vendor}"
    started = time.perf_counter()
    with heavy_lock(f"capture-{lesson_id}") as lock_info:
        emitted_stdout = io.StringIO()
        emitted_stderr = io.StringIO()
        with contextlib.redirect_stdout(emitted_stdout), contextlib.redirect_stderr(emitted_stderr):
            payload, lines = lesson_payload(lesson_id, live=args.live, vendor=args.vendor)
        duration = time.perf_counter() - started
        if lesson_id in OPENAI_LESSONS:
            capture_mode = "live" if args.live else "replay"
        elif lesson_id == "ev-7-1":
            capture_mode = "vendor-live" if args.vendor != "offline" else "vendor-replay"
        else:
            capture_mode = "offline"
        mode_label = {
            "live": "LIVE · llamada registrada en ledger",
            "replay": "REPLAY · caché por request hash",
            "vendor-live": "VENDOR LIVE · upload sin llamadas OpenAI",
            "vendor-replay": "REPLAY · export vendor guardado",
            "offline": "OFFLINE · cálculo determinista",
        }[capture_mode]
        summary = (
            "\n".join([f"{lesson_id} · {mode_label}", *lines, f"Duración: {duration:.3f}s"]) + "\n"
        )
        stdout = emitted_stdout.getvalue() + summary
        stderr = emitted_stderr.getvalue()
        stdout_ansi = (
            emitted_stdout.getvalue()
            + f"\x1b[1;36m{lesson_id}\x1b[0m · {mode_label}\n"
            + "\n".join(lines)
            + f"\nDuración: {duration:.3f}s\n"
        )
        write_capture_package(
            lesson_id,
            command=command,
            stdout=stdout,
            stderr=stderr,
            stdout_ansi=stdout_ansi,
            provider=payload["provider"],
            model_id=payload["model_id"],
            duration_seconds=duration,
            key_values=payload["key_values"],
            artifacts=payload["artifacts"],
            capture_dir=args.capture_dir,
            run_extra={
                "heavy_lock": lock_info,
                "live_requested": args.live,
                "capture_mode": capture_mode,
                "redaction_status": "passed",
            },
        )
    sys.stdout.write(stdout)
    sys.stderr.write(stderr)
