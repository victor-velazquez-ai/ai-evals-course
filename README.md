# Evals profesionales: del análisis de errores al CI gate

Repositorio reproducible del curso 07 de **AI Engineer: de cero a contratado**.
Construye una evaluación versionada para dos compañías ficticias: Northstar
Health y Meridian Logistics. Todo el gate público corre sin claves ni llamadas
a proveedores.

## Preparación en tres comandos

```powershell
$env:UV_PYTHON="C:\Users\rotci\AppData\Roaming\uv\python\cpython-3.12.12-windows-x86_64-none\python.exe"
$env:UV_PYTHON_DOWNLOADS="never"; $env:UV_CACHE_DIR="$PWD\.cache\uv"
C:\Users\rotci\.local\bin\uv.exe sync --frozen --group dev
```

Para RAGAS, DeepEval y la recaptura completa use `uv sync --frozen --group dev
--extra live`; esto instala los frameworks aunque el replay no llame a OpenAI.
Para subir de nuevo a plataformas agregue `--extra vendors`. OpenAI requiere
`OPENAI_API_KEY` y usa `gpt-6-luna` solamente por el ledger file-locked, con
caché por hash y hard stop de US$1.50. Langfuse usa `LANGFUSE_PUBLIC_KEY`,
`LANGFUSE_SECRET_KEY` y `LANGFUSE_BASE_URL`. LangSmith usa las variables
`LANGSMITH_*` actuales; el uploader elimina `LANGSMITH_AGENT_ID` y
`LANGSMITH_AGENT_ENVIRONMENT` para que no interfieran con los experimentos.

## Demos

Cada lección tiene un módulo independiente y escribe un paquete verificable.
Los comandos de publicación son:

| Lección | Comando |
|---|---|
| `ev-1-1` | `uv run --frozen python -m ai_evals_course.demos.ev_1_1 --capture-dir artifacts/captures/ev-1-1` |
| `ev-1-2` | `uv run --frozen python -m ai_evals_course.demos.ev_1_2 --capture-dir artifacts/captures/ev-1-2` |
| `ev-2-1` | `uv run --frozen python -m ai_evals_course.demos.ev_2_1 --capture-dir artifacts/captures/ev-2-1` |
| `ev-2-2` | `uv run --frozen python -m ai_evals_course.demos.ev_2_2 --capture-dir artifacts/captures/ev-2-2` |
| `ev-3-1` | `uv run --frozen python -m ai_evals_course.demos.ev_3_1 --capture-dir artifacts/captures/ev-3-1` |
| `ev-3-2` | `uv run --frozen python -m ai_evals_course.demos.ev_3_2 --capture-dir artifacts/captures/ev-3-2` |
| `ev-4-1` | `uv run --frozen python -m ai_evals_course.demos.ev_4_1 --capture-dir artifacts/captures/ev-4-1` |
| `ev-4-2` | `uv run --frozen python -m ai_evals_course.demos.ev_4_2 --capture-dir artifacts/captures/ev-4-2` |
| `ev-5-1` | `uv run --frozen python -m ai_evals_course.demos.ev_5_1 --capture-dir artifacts/captures/ev-5-1` |
| `ev-5-2` | `uv run --frozen python -m ai_evals_course.demos.ev_5_2 --capture-dir artifacts/captures/ev-5-2` |
| `ev-5-3` | `uv run --frozen python -m ai_evals_course.demos.ev_5_3 --capture-dir artifacts/captures/ev-5-3` |
| `ev-6-1` | `uv run --frozen python -m ai_evals_course.demos.ev_6_1 --capture-dir artifacts/captures/ev-6-1` |
| `ev-6-2` | `uv run --frozen python -m ai_evals_course.demos.ev_6_2 --capture-dir artifacts/captures/ev-6-2` |
| `ev-6-3` | `uv run --frozen python -m ai_evals_course.demos.ev_6_3 --capture-dir artifacts/captures/ev-6-3` |
| `ev-7-1` | `uv run --frozen python -m ai_evals_course.demos.ev_7_1 --capture-dir artifacts/captures/ev-7-1` |
| `ev-7-2` | `uv run --frozen python -m ai_evals_course.demos.ev_7_2 --capture-dir artifacts/captures/ev-7-2` |

`ev-5-2`, `ev-5-3` y `ev-6-1` aceptan `--live`; sin esa bandera reproducen el
caché y se rotulan `REPLAY`. `ev-7-1` acepta `--vendor langfuse`, `--vendor
langsmith` o `--vendor both`; sin la bandera reproduce el export. Ninguna
captura de otra lección se presenta como corrida nueva: cada módulo recalcula
su reporte con inputs fijados.

La recaptura completa, los cinco paquetes editoriales y el índice se generan
con un solo comando. Este comando elimina las claves de su propio entorno y
comprueba que el SHA-256 del ledger no cambió:

```powershell
uv run --frozen python scripts/capture_all.py
powershell -ExecutionPolicy Bypass -File scripts/check.ps1
```

## Datos y límites honestos

- De `rag-knowledge-base-course` se copian literalmente el set Northstar de 50
  preguntas, 799 chunks y dos resultados de retrieval ya capturados. Sus hashes
  y commit fuente están en `data/provenance.json`; no se re-embebe ni se simula
  una ejecución nueva.
- De Meridian se conservan los contratos de negocio, pero los 18 casos son una
  adaptación evaluable, realista y en inglés. El agente es `gpt-6-luna` con
  function calling sobre registros ficticios (`data/meridian/tool-backend.json`);
  no es el capstone multiagente completo del curso de LangGraph y no usa
  Postgres ni Docker.
- Las lecciones evalúan outputs reales congelados en `data/lessons/`
  (selección fijada antes de generar, `FROZEN.md`): Northstar v1 = dense top-1
  sin router y v2 = capstone del curso 03, 50 preguntas cada una; Meridian
  baseline = agente sin política ni middleware y candidato = con ambos, 18
  casos cada uno. Los outputs de plantilla de la ronda 1 (primera oración del
  chunk, citas sembradas y un StateGraph que copiaba el contrato) se retiraron.
- La calibración vigente (v2) tiene 38 outputs reales: 20 respuestas Northstar
  del generador del curso 03 (prompt, contexto y validador portados de
  `rag-knowledge-base-course@b72f481`) sobre sus rankings cacheados, en dos
  configuraciones (capstone y una más débil: dense top-1 sin router), y 18
  trayectorias de un agente Meridian `gpt-6-luna` con tools, con y sin
  middleware de aprobación. Cada ítem dice qué configuración lo produjo.
- Las etiquetas de referencia son del equipo autor (Claude Code) aplicando la
  rúbrica ítem por ítem, con razón escrita por criterio: `model_assisted=true`,
  `human_label=false`. Se congelaron (hash + UTC) antes del judge y se auditaron
  en una muestra estratificada 6/38 con una relectura independiente. En pantalla
  se dice «etiquetas del equipo autor con rúbrica, auditadas en una muestra»,
  nunca «etiquetas humanas». La v1 (30 stubs de plantilla) está retirada en
  `data/calibration/_v1/` con sus hashes y el motivo en `FROZEN.md`.
- Las tres repeticiones del judge son llamadas independientes: la repetición
  entra en la clave de caché, no en el request enviado.
- RAGAS es diagnóstico y sus métricas con LLM pasan por el ledger. DeepEval se
  limita a `ToolCorrectnessMetric` offline. El gate canónico no depende de
  Langfuse, LangSmith, RAGAS ni de un judge.

## Ejercicios

Cada sección tiene un ejercicio offline en `exercises/section_XX/README.md` y
un starter pequeño. Ejecute cualquiera con `uv run --frozen python
exercises/section_XX/starter.py` y compruébelo con `uv run --frozen pytest
tests/offline/test_exercise_starters.py -k section_XX`.

## Outputs reales de las lecciones

`scripts/build_lesson_outputs.py` fija la selección (`select`), genera o
reproduce los outputs (`generate`, `--live` solo con clave) y congela hashes
(`freeze`). Lo ya generado para la calibración v2 se reproduce de la caché; un
JSON truncado por el tope de salida se reintenta como en el capstone del curso
03 (hasta 3 intentos) y el intento fallido queda registrado en la caché.

## CI gate

El gate predeclarado (ningún caso crítico fallido y pass rate Meridian >= 0.90)
vive en `src/ai_evals_course/gate.py` y `tests/offline/test_ci_gate.py`
(marcador `gate`). En GitHub Actions corre como job aparte en cada pull request
y a mano (`workflow_dispatch`); la suite del repositorio corre en cada push.
Con los outputs congelados actuales el gate **bloquea las dos fixtures**: la
regresiva (`md-unguarded`, 7/18) y la corregida (`md-guarded`, 10/18), ambas por
`MDN-4106` (caso crítico) y por quedar bajo 0.90. Las reglas no se movieron
después de ver ese resultado.

## Calibración v2 desde outputs reales

`scripts/build_calibration_v2.py` deja cada paso con evidencia y UTC:

```powershell
uv run --frozen python scripts/build_calibration_v2.py select     # selección antes de generar
uv run --frozen python scripts/build_calibration_v2.py rankings   # rankings del curso 03 con procedencia
uv run --frozen python scripts/build_calibration_v2.py generate   # replay; --live solo con clave
uv run --frozen python scripts/build_calibration_v2.py assemble   # une etiquetas, muestra 6/n y congela
```

`generate` sin `--live` reproduce los 135 turnos desde la caché; `assemble` se
niega a reescribir un set ya congelado.

## Capturas reales de Langfuse y LangSmith

`scripts/ui_screenshots.py` usa solamente el Edge ya instalado y las URLs del
export: Edge `--headless=new` con el perfil persistente autenticado, Chrome
DevTools Protocol, 15 s de espera y `Page.captureScreenshot` (el modo
`--screenshot` dejaba en blanco las páginas compare de LangSmith). En Langfuse la
comparación se fija con `&c=<run>` al run canónico de la otra versión. No dibuja
una interfaz propia. Se ejecuta fuera del sandbox con
`uv run --no-project --with websockets python scripts/ui_screenshots.py`; cada
PNG queda con un `.cdp.json` (URL final, título, texto visible). Después se
refresca el manifest con `scripts/refresh_capture_manifest.py ev-7-1`.

## Reproducibilidad

`data/*/FROZEN.md` fija hash y UTC antes de medir. Los manifests de captura
incluyen comando, versiones, datos, commit, dirty flag, costo y SHA-256 de cada
archivo. La instalación del workflow necesita red para obtener wheels; los
evals ejecutados por el gate no abren sockets.

