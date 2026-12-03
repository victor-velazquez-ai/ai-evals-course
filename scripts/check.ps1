# Atajo de Windows para scripts/check.py (en macOS o Linux use el comando de Python).
# Opcionales del autor: COURSE_UV (ruta de uv) y COURSE_PYTHON (intérprete fijo).
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$uv = if ($env:COURSE_UV) { $env:COURSE_UV } else { "uv" }
if ($env:COURSE_PYTHON) {
    $env:UV_PYTHON = $env:COURSE_PYTHON
    $env:UV_PYTHON_DOWNLOADS = "never"
}
$env:PYTHONUTF8 = "1"

Push-Location $repo
try {
    & $uv run --frozen --group dev python scripts/check.py
    $code = $LASTEXITCODE
}
finally {
    Pop-Location
}
exit $code
