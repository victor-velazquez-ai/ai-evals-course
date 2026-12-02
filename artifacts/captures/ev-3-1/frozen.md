# Calibración congelada

## v2 — VIGENTE: outputs reales, etiquetas del equipo autor con rúbrica

- UTC de congelamiento: `2026-12-02T20:54:28.414461+00:00` (antes de cualquier llamada del judge sobre v2)
- Selección fijada antes de generar: `v2-selection.json` UTC `2026-12-02T20:46:22.035298+00:00`
- n=38: 21 pass / 17 fail (como cayeron los outputs reales).
- Productor de etiquetas: `lead team (Claude Code) with rubric`, `model_assisted=true`,
  `human_label=false`. No son etiquetas humanas. Rúbrica `judge-rubric-1.0.0` sin cambios.
- Fuentes: Northstar = generador del curso 03 (prompt, contexto y validador portados de
  `rag-knowledge-base-course@b72f481`) sobre sus rankings cacheados, `gpt-6-luna` por el ledger;
  Meridian = agente `gpt-6-luna` con function calling sobre `data/meridian/tool-backend.json`.
- SHA-256:
  - `labels.jsonl`: `a91e733a8d68ba7d32a6bb151600a464e98723428027dfb0998940bb681115ec`
  - `audit-sample.json`: `bce398007c5350bdd41a03ac921d093103ff8aa1afa09cd4340ad617e4587ba7`
  - `rubric.json`: `f3a5d7682e4960f6ba6206aa7dc59c54a0ea53f165a99b06d47e50cccd3413f0`
  - `v2-selection.json`: `eaac714d2ab47062d97f63ce17a61554e991af3e17d276681656688ef46872e3`
  - `v2-outputs.jsonl`: `2f2c50bbceddaa7631d0934e98e8362e3b34882064365ca2961bdf80ff557800`
  - `v2-generation.json`: `8d34b62271ae59c653ace5a3e6ee7e7631995f85d630bdba96353d060384ab62`
  - `v2-reference-labels.json`: `f1c30b40c77be7baa1f3b89252c29c77a62a2b58f7fb2689f3c82313734f12e9`
  - `../meridian/tool-backend.json`: `23e740a2e799124f7a86e6d567e14c4fad55d9239f29289a81f769cd0ff350f7`
  - `../northstar/retrieval-capstone.json`: `81bc781e3b0af6e47ad17927f96b0706139e898602bd6b24149bdeee0539ddd1`
  - `../northstar/retrieval-dense.json`: `926208f92db38ceb7ec6c7a9603ac426ff9570d8b6bbc1796b31942188588de8`
- Muestra de auditoría (6/38, elegida al congelar): `cal2-ns-q12`, `cal2-ns-q01`, `cal2-ns-q49`, `cal2-md-mdn-4101`, `cal2-md-mdn-4107`, `cal2-md-mdn-4104`
- Correcciones posteriores: ninguna.

## v1 — RETIRADA (2-dic-2026)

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

## Auditoría v2 (después del congelamiento y antes del judge)

- Resultado: `audit-result.json` (copia operativa en `.coord/audit-result.json`).
- Auditor: `lead team (Claude Code)`, relectura independiente sin las etiquetas
  de la primera pasada ni resultados del judge (no existían todavía). No es humana.
- 6/6 veredictos coinciden; 17/18 criterios coinciden. Desacuerdo listado:
  `cal2-md-mdn-4107` · `grounded_correctness` (pass vs fail, limítrofe; el
  veredicto es fail con ambas lecturas).
- Cambios de etiqueta por la auditoría: ninguno.

## Corridas del judge sobre v2 (mismas etiquetas y umbrales)

- Corrida 1 (`artifacts/judge-runs/v2-run1-cached-repetitions/`): el código
  heredado de v1 no incluía la repetición en el request, así que las
  repeticiones 2 y 3 eran reproducciones de caché de la 1 (también en v1: 90
  hashes, 30 únicos). Resultado: acuerdo 0.842, κ 0.673, sesgo de posición 0.30,
  verbosidad 0.40; pairwise 72/120, delta 0.425.
- Corrida 2 (vigente): la repetición entra en la clave de caché y cada una es una
  llamada independiente (114 hashes únicos en calibración). Además, el lote
  pairwise sube de 256 a 1,024 tokens de salida porque un lote real quedó
  truncado (`invalid_or_truncated_json` en el ledger); el veredicto de
  calibración conserva 256. No se tocaron etiquetas, rúbrica ni umbrales.
