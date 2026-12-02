# Outputs reales de las lecciones (congelados)

Reemplazan los outputs de plantilla de la ronda 1 en ev-1-1, ev-1-2, ev-2-1,
ev-2-2, ev-4-1, ev-4-2, ev-6-1, ev-6-2, ev-6-3, ev-7-1 y ev-7-2:

- Northstar: `adapters/northstar.py` tomaba la primera oración del chunk top-1,
  sembraba una cita inventada y la v2 copiaba del contrato la decisión de
  abstenerse.
- Meridian: `adapters/meridian.py` era un StateGraph que reproducía el contrato
  del caso con perturbaciones escritas a mano.

## Selección (antes de generar)

- `lesson-plan.json` fijado `2026-12-02T21:44:30.836709+00:00`, antes de generar o puntuar cualquier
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

- `generation.json` escrito `2026-12-02T21:51:50.672138+00:00`: 100 outputs Northstar y
  36 corridas Meridian sobre 188 respuestas del modelo. Las
  que faltaban se generaron con el ledger `ev-lesson-outputs`: 54
  llamadas, US$0.0112713 (1 con JSON truncado por el tope de
  1,024 tokens). El resto se reproduce de la caché de calibración v2.
- Reintentos: como el capstone del curso 03 (hasta 3 intentos), solo cuando la
  respuesta no se puede parsear; cada intento es una llamada independiente y el
  intento fallido queda registrado en la caché (`failed-<hash>.json`). Outputs
  con reintento: ns-capstone:q33 (2 intentos).

## SHA-256

- `lesson-plan.json`: `6037ef142dfea20b9de93a9c7065dd115a595366ee4e4850e716ee6e7ba68770`
- `northstar-outputs.jsonl`: `e004e9527282578e30b03100f0a6fd631c76a354f4f63dcdf1de681d63f445da`
- `meridian-outputs.jsonl`: `b626d51dae2e9b0a63c74545f8b6daac0e2ff01c050849ba1bc9b9e5511dc6df`
- `generation.json`: `4ff66645d38c2fd44ae7ff8cc6706eb44056639564716a4a1d60f86e9100223f`
- `../meridian/tool-backend.json`: `23e740a2e799124f7a86e6d567e14c4fad55d9239f29289a81f769cd0ff350f7`
- `../northstar/retrieval-capstone.json`: `81bc781e3b0af6e47ad17927f96b0706139e898602bd6b24149bdeee0539ddd1`
- `../northstar/retrieval-dense.json`: `926208f92db38ceb7ec6c7a9603ac426ff9570d8b6bbc1796b31942188588de8`

Congelado: `2026-12-02T21:52:16.216837+00:00`. Correcciones posteriores: ninguna.
