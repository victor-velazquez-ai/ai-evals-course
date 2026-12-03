# Evals profesionales: del análisis de errores al CI gate

Repositorio reproducible del curso 07 de **AI Engineer: de cero a contratado**.
Construye una evaluación versionada para dos compañías ficticias: Northstar
Health y Meridian Logistics. Todo el gate público corre sin claves ni llamadas
a proveedores.

## Preparación

Funciona en Windows, macOS y Linux. Necesita [uv](https://docs.astral.sh/uv/getting-started/installation/)
y git; uv instala por su cuenta el Python que pide el repo (3.12, fijado en
`.python-version`).

```bash
git clone <url-de-este-repo> ai-evals-course
cd ai-evals-course
uv sync --frozen --group dev
```

Las claves solo hacen falta para los pasos en vivo (tabla de abajo). Si va a
usarlas, copie la plantilla, que contiene solo nombres de variables, y complete
lo que necesite. `.env` está en `.gitignore`:

```bash
cp .env.example .env            # PowerShell: Copy-Item .env.example .env
```

Compruebe la instalación. No necesita claves ni red y no escribe fuera del repo:

```bash
uv run --frozen python scripts/check.py
```

En Windows también sirve `powershell -ExecutionPolicy Bypass -File scripts/check.ps1`.
El check valida el lock, corre Ruff y la suite offline (la misma selección que
GitHub Actions) y verifica datos, las 16 capturas y los cinco paquetes contra sus
manifests SHA-256.

## Qué corre sin claves y qué cuesta

| Paso | Necesita | Costo de referencia (ledger del repo) |
|---|---|---|
| Suite offline, `scripts/check.py`, ejercicios | nada | 0 |
| Demos de las 16 lecciones sin banderas (replay/offline) | nada; `ev-6-1` y `ev-6-2` necesitan además `uv sync --frozen --group dev --extra live` (instala RAGAS y DeepEval, no llama a OpenAI) | 0 |
| Gate (`uv run --frozen pytest -m gate`) | nada | 0 (hoy bloquea, ver «CI gate») |
| `ev-5-2 --live` (judge: calibración y bias) | `OPENAI_API_KEY` con acceso a `gpt-6-luna`, `--extra live` | US$0.027 (168 llamadas) |
| `ev-5-3 --live` (pairwise) | igual | US$0.008 (30 llamadas) |
| `ev-6-1 --live` (RAGAS con LLM y embeddings) | igual | hasta US$0.037 (140 llamadas, incluye una corrida retirada) |
| `build_calibration_v2.py generate --live` | igual | US$0.017 (135 llamadas) |
| `build_lesson_outputs.py generate --live` | igual | US$0.011 (54 llamadas) |
| `ev-7-1 --vendor langfuse\|langsmith\|both` | cuenta de Langfuse y/o LangSmith (sirve el plan gratuito), `--extra vendors` | 0 en OpenAI: sube resultados ya puntuados |

Todo lo de OpenAI pasa por el ledger `artifacts/ledger/openai-ledger.json`, con
caché por hash de request y un tope duro de US$1.50 para el ledger completo
(hoy registra unos US$0.10 del equipo autor). Con la caché comprometida en
`artifacts/cache/`, `--live` solo llama a OpenAI en los requests cuyo hash no
está en caché: repetir una corrida sin cambios no gasta nada. Las cifras son las
observadas por el equipo autor; los precios del proveedor pueden cambiar.

### Pasos en vivo con claves

`scripts/with_secrets.py` carga las claves de su alcance y ejecuta el comando
que va después de `--` con el Python del repo. Lee, en este orden, el entorno
del proceso y `.env`; nunca imprime valores, solo los nombres cargados.

```bash
uv sync --frozen --group dev --extra live --extra vendors
uv run --frozen python scripts/with_secrets.py --scope openai -- -m ai_evals_course.demos.ev_5_2 --capture-dir artifacts/captures/ev-5-2 --live
uv run --frozen python scripts/with_secrets.py --scope vendors -- -m ai_evals_course.demos.ev_7_1 --capture-dir artifacts/captures/ev-7-1 --vendor both
```

En Windows, `scripts/load-secrets.ps1 -Scope openai -m ai_evals_course.demos.ev_5_2 --live`
hace lo mismo. Langfuse usa `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` y
`LANGFUSE_BASE_URL`; LangSmith, `LANGSMITH_API_KEY` (más `LANGSMITH_ENDPOINT` y
`LANGSMITH_WORKSPACE_ID` si su cuenta los requiere). El uploader usa el `Client`
explícito: no active `LANGSMITH_TRACING` y elimina `LANGSMITH_AGENT_ID` y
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

Cada demo reescribe su carpeta versionada en `artifacts/captures/`: con
`git diff artifacts/captures/ev-1-1` ve qué cambió (fecha UTC, duración) y con
`git restore artifacts/captures` vuelve al estado publicado. `ev-7-1` por separado
deja su carpeta sin los screenshots reales de Langfuse y LangSmith (no los
regenera); `git restore artifacts/captures/ev-7-1` los recupera y
`scripts/capture_all.py` los preserva.

La recaptura completa (16 lecciones en replay) y los cinco paquetes editoriales
se generan con un solo comando. Necesita `--extra live`, elimina las claves de
su propio entorno y comprueba que el SHA-256 del ledger no cambió:

```bash
uv sync --frozen --group dev --extra live
uv run --frozen python scripts/capture_all.py
uv run --frozen python scripts/check.py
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
niega a reescribir un set ya congelado. `rankings` lee el repo del curso 03
(`rag-knowledge-base-course`) clonado junto a este, o donde indique
`COURSE_RAG_REPO`; `scripts/build_fixtures.py` lee además el del curso de
LangGraph (`COURSE_LANGGRAPH_REPO`). Son herramientas del equipo autor: reescriben
datos ya congelados y no hace falta correrlas para seguir el curso.

## Capturas reales de Langfuse y LangSmith

Las capturas de `artifacts/captures/ev-7-1/` ya están en el repo. Rehacerlas es
un paso del equipo autor, solo para Windows: `scripts/ui_screenshots.py` usa el
Edge ya instalado (`COURSE_EDGE` cambia la ruta) con un perfil ya autenticado en
ambas plataformas (`COURSE_EDGE_PROFILE`; por defecto `.cache/edge-profile`, que
empieza vacío y sin sesión) y las URLs del export. Corre Edge `--headless=new`,
Chrome DevTools Protocol, 15 s de espera y `Page.captureScreenshot` (el modo
`--screenshot` dejaba en blanco las páginas compare de LangSmith). En Langfuse la
comparación se fija con `&c=<run>` al run canónico de la otra versión. No dibuja
una interfaz propia. Se ejecuta con
`uv run --no-project --with websockets python scripts/ui_screenshots.py`; cada
PNG queda con un `.cdp.json` (URL final, título, texto visible). Después se
refresca el manifest con `uv run --frozen python scripts/refresh_capture_manifest.py ev-7-1`.

## Reproducibilidad

`data/*/FROZEN.md` fija hash y UTC antes de medir. Los manifests de captura
incluyen comando, versiones, datos, commit, dirty flag, costo y SHA-256 de cada
archivo. La instalación del workflow necesita red para obtener wheels; los
evals ejecutados por el gate no abren sockets.

## Variables opcionales del equipo autor

Ningún paso del alumno las necesita. Sin ellas el repo no escribe fuera de su
carpeta: el lock de trabajos pesados vive en `.coord/heavy.lock` y no hay espejo
editorial.

| Variable | Efecto |
|---|---|
| `COURSE_STUDIO_ASSETS` | Carpeta del estudio de video: cada captura se copia ahí, `scripts/build_index.py` escribe su `INDEX.md` y `validate_artifacts.py`/`check.py` validan el espejo. |
| `COURSE_SECRETS_DIR` | Carpeta con `openai-clave.txt`, `langfuse.txt` y `langsmith.txt`; `with_secrets.py` la lee después del entorno y antes de `.env`. |
| `COURSE_UV`, `COURSE_PYTHON` | `uv` y el intérprete que usan `check.ps1` y `load-secrets.ps1` (por defecto, `uv` del PATH y el Python que elija uv). |
| `COURSE_HEAVY_LOCK` | Lock compartido de máquina; con esta variable los demos y generadores esperan además 4,000 MB de RAM libre. |
| `COURSE_EDGE`, `COURSE_EDGE_PROFILE` | Edge y perfil autenticado para `ui_screenshots.py`. |
| `COURSE_RAG_REPO`, `COURSE_LANGGRAPH_REPO` | Repos fuente de los cursos 03 y de LangGraph para reconstruir fixtures y rankings. |

Algunas constantes del código conservan la ruta original del equipo autor en
líneas que muestran los videos (por ejemplo `config.py`, líneas 14–15); el final
de `config.py` las reemplaza con estas variables, así que no se usan.
