"""Genera el índice narrable desde run.json y el ledger, nunca desde cifras manuales.

El índice es material del estudio de video: se escribe en COURSE_STUDIO_ASSETS/INDEX.md
y, si esa variable no existe, el script termina sin escribir nada.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CAPTURES = ROOT / "artifacts" / "captures"
STUDIO_ASSETS = os.getenv("COURSE_STUDIO_ASSETS", "").strip()
OUTPUT = Path(STUDIO_ASSETS).expanduser() / "INDEX.md" if STUDIO_ASSETS else None

LESSONS = tuple(
    f"ev-{section}-{lesson}"
    for section, count in ((1, 2), (2, 2), (3, 2), (4, 2), (5, 3), (6, 3), (7, 2))
    for lesson in range(1, count + 1)
)
TITLES = {
    "ev-1-1": "De demo correcta a suite congelada",
    "ev-1-2": "Contrato de trazas",
    "ev-2-1": "Codificación abierta",
    "ev-2-2": "Taxonomía axial",
    "ev-3-1": "Labels con procedencia",
    "ev-3-2": "Probes sintéticos",
    "ev-4-1": "Harness determinista dual",
    "ev-4-2": "Evidencia por check",
    "ev-5-1": "Rúbrica binaria",
    "ev-5-2": "Calibración y bias",
    "ev-5-3": "Pairwise balanceado",
    "ev-6-1": "RAGAS 0.4.4",
    "ev-6-2": "DeepEval 4.3.7 offline",
    "ev-6-3": "Trayectoria del agente y prueba del oráculo",
    "ev-7-1": "Experimento portable en dos vendors",
    "ev-7-2": "CI gate con las dos fixtures",
}


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    if OUTPUT is None:
        return  # sin COURSE_STUDIO_ASSETS no hay estudio que indexar
    ledger = read_json(ROOT / "artifacts" / "ledger" / "openai-ledger.json")
    cost_by_lesson: dict[str, float] = {}
    for call in ledger["calls"]:
        lesson = call.get("lesson_id", "unknown")
        cost_by_lesson[lesson] = cost_by_lesson.get(lesson, 0.0) + float(call.get("cost_usd", 0))
    total = sum(cost_by_lesson.values())
    current_judge = set()
    for lesson, name in (
        ("ev-5-2", "calibration-report.json"),
        ("ev-5-2", "bias-report.json"),
        ("ev-5-3", "pairwise-report.json"),
    ):
        current_judge.update(read_json(CAPTURES / lesson / name)["request_hashes"])
    retired = [
        call
        for call in ledger["calls"]
        if call.get("lesson_id") in {"ev-5-2", "ev-5-3"}
        and call["request_hash"] not in current_judge
    ]
    retired_cost = sum(float(call.get("cost_usd", 0)) for call in retired)
    lines = [
        "# Capturas del curso 07 · Evals profesionales",
        "",
        "Índice generado desde los `run.json` y el ledger. Los costos son uso observado reconciliado; una respuesta RAGAS truncada antes de que el wrapper conservara `usage` no está incluida en el total.",
        "",
        f"**OpenAI observado y reconciliado:** US${total:.10f}. **Hard stop:** US$1.50.",
        "",
        "**Calibración v2 (vigente):** 38 outputs reales (Northstar con el generador del curso 03; Meridian con un agente `gpt-6-luna`), etiquetas del equipo autor con rúbrica, auditadas en una muestra 6/38. No son etiquetas humanas. La v1 (30 stubs de plantilla) quedó retirada en `data/calibration/_v1/`.",
        "",
        f"- Generación de outputs reales `ev-cal-v2-build`: US${cost_by_lesson.get('ev-cal-v2-build', 0.0):.10f}.",
        f"- Outputs reales de las lecciones `ev-lesson-outputs` (los que faltaban para 50 preguntas x 2 configuraciones Northstar; congelados en `data/lessons/`): US${cost_by_lesson.get('ev-lesson-outputs', 0.0):.10f}.",
        f"- Llamadas del judge que no alimentan las capturas vigentes (siguen en el ledger, no se narran): {len(retired)} entradas, US${retired_cost:.10f}: el judge v1 sobre stubs y las llamadas pairwise v2 con tope de 256 tokens que se reemplazaron ({sum(c.get('status') == 'invalid_or_truncated_json' for c in retired)} truncada). El costo por lección de `ev-5-2`/`ev-5-3` abajo incluye esas entradas.",
        "",
        "**Outputs de las lecciones:** desde el 2-dic (ronda de outputs reales), ev-1-1, ev-1-2, ev-2-x, ev-4-x, ev-6-x, ev-7-1 y ev-7-2 leen outputs reales congelados en `data/lessons/` (Northstar v1 = dense top-1 sin router, v2 = capstone del curso 03; Meridian baseline = agente sin política ni middleware, candidato = con ambos). La selección se fijó antes de generar (`data/lessons/FROZEN.md`). Ninguna lección usa ya los outputs de plantilla de la ronda 1.",
        "",
    ]
    ragas_capture_cost = read_json(CAPTURES / "ev-6-1" / "ragas-results.json")["cost_usd"]
    for lesson in LESSONS:
        run = read_json(CAPTURES / lesson / "run.json")
        command = (CAPTURES / lesson / "command.txt").read_text(encoding="utf-8").strip()
        versions = run["package_versions"]
        selected = [
            f"{name}={versions[name]}"
            for name in ("ai-evals-course", "openai", "ragas", "deepeval", "langfuse", "langsmith")
            if versions.get(name) not in {None, "not-installed"}
        ]
        provider = run["provider"]
        model = run.get("model_id") or "—"
        if provider == "claude-sub":
            model = "no narrable"
        values = json.dumps(run["key_values"], ensure_ascii=False, sort_keys=True)
        lines.extend(
            [
                f"## {lesson} — {TITLES[lesson]}",
                "",
                f"- Comando: `{command}`",
                f"- Modo: `{run.get('capture_mode', 'legacy')}`; provider/modelo: `{provider}` / `{model}`",
                f"- UTC: `{run['timestamp_utc']}`; duración: `{run['duration_seconds']:.3f}s`",
                f"- Costo OpenAI observado de la lección: `US${cost_by_lesson.get(lesson, 0.0):.10f}`"
                + (
                    f" (esta captura, requests únicos: `US${ragas_capture_cost:.10f}`; el resto es la corrida de la ronda 1 sobre outputs de plantilla y no se narra)"
                    if lesson == "ev-6-1"
                    else ""
                ),
                f"- Versiones relevantes: `{', '.join(selected) or 'base offline'}`",
                f"- Valores narrables: `{values}`",
                f"- Captura: `artifacts/captures/{lesson}/` y espejo `video-studio/assets/ev-es/{lesson}/`",
                "",
            ]
        )
    screenshot_count = sum(
        1
        for vendor in ("langfuse", "langsmith")
        for _ in (CAPTURES / "ev-7-1").glob(f"{vendor}-*.png")
    )
    lines.extend(
        [
            "## Paquetes editoriales",
            "",
            "- `ev-d1-error-analysis`: 24 trazas, códigos y taxonomía.",
            "- `ev-d2-deterministic`: 50 + 18 resultados y fallos localizados.",
            "- `ev-d3-judge`: labels, caché, calibración, bias y pairwise.",
            "- `ev-d4-frameworks`: RAGAS, DeepEval, ledger, caché y versiones.",
            "- `ev-d5-vendors-ci`: export vendor, comandos de UI y CI gate con las dos fixtures.",
            "",
            f"Screenshots reales presentes: **{screenshot_count}**. Mientras sea cero, el paso externo exacto está en `.coord/lead-run.md`; no existe una UI imitada.",
            "",
            "La comparación opcional `claude-sub` se cortó por la ruta de producción. No hay cifras Claude narrables ni una captura presentada como equivalente de API.",
            "",
        ]
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"INDEX escrito en {OUTPUT}")


if __name__ == "__main__":
    main()
