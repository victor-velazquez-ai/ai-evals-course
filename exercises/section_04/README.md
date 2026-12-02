# Ejercicio 04 — Scorer determinista

Separe checks de status, herramientas y aprobación. La salida debe conservar un
`reason_code` por fallo para localizarlo sin revisar todo el texto.

```powershell
uv run --frozen python exercises/section_04/starter.py
uv run --frozen pytest tests/offline/test_exercise_starters.py -k section_04
```
