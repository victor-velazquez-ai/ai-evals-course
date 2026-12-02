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
  adaptación evaluable, realista y en inglés. No es el capstone multiagente
  completo y no usa Postgres, Docker ni generación para decidir herramientas.
- Las 30 etiquetas de calibración vienen de gold/contratos deterministas. No son
  etiquetas producidas por el judge ni se llaman humanas. Víctor audita una
  muestra estratificada de 6/30 indicada en `.coord/lead-run.md`.
- RAGAS es diagnóstico y sus métricas con LLM pasan por el ledger. DeepEval se
  limita a `ToolCorrectnessMetric` offline. El gate canónico no depende de
  Langfuse, LangSmith, RAGAS ni de un judge.

## Ejercicios

Cada sección tiene un ejercicio offline en `exercises/section_XX/README.md` y
un starter pequeño. Ejecute cualquiera con `uv run --frozen python
exercises/section_XX/starter.py` y compruébelo con `uv run --frozen pytest
tests/offline/test_exercise_starters.py -k section_XX`.

## Capturas reales de Langfuse y LangSmith

`scripts/ui_screenshots.py` usa solamente el Edge ya instalado y las URLs del
export. No dibuja una interfaz propia. El perfil persistente se autentica una
vez fuera del sandbox; después se refresca el manifest con
`scripts/refresh_capture_manifest.py ev-7-1`. El comando exacto para el lead se
registra en `.coord/lead-run.md` (directorio operativo excluido de Git).

## Reproducibilidad

`data/*/FROZEN.md` fija hash y UTC antes de medir. Los manifests de captura
incluyen comando, versiones, datos, commit, dirty flag, costo y SHA-256 de cada
archivo. La instalación del workflow necesita red para obtener wheels; los
evals ejecutados por el gate no abren sockets.

