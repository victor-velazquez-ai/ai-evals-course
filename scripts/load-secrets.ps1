# Ejecuta un comando Python del repo con las claves de su alcance (ver scripts/with_secrets.py).
# Lee el entorno del proceso, COURSE_SECRETS_DIR si está definida y `.env` en la raíz.
# Nunca imprime valores. Opcionales: COURSE_UV y COURSE_PYTHON.
#
#   powershell -ExecutionPolicy Bypass -File scripts/load-secrets.ps1 -Scope openai -m ai_evals_course.demos.ev_5_2 --live
#
# En macOS o Linux use directamente:
#   uv run --frozen python scripts/with_secrets.py --scope openai -- -m ai_evals_course.demos.ev_5_2 --live
param(
    [ValidateSet("openai", "vendors", "all")]
    [string]$Scope = "all"
)
# Script simple (sin [Parameter()]): lo que no es -Scope llega intacto en $args.
$PythonArgs = @($args)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$uv = if ($env:COURSE_UV) { $env:COURSE_UV } else { "uv" }
if ($env:COURSE_PYTHON) {
    $env:UV_PYTHON = $env:COURSE_PYTHON
    $env:UV_PYTHON_DOWNLOADS = "never"
}
if ($PythonArgs.Count -eq 0) { throw "Falta el comando de Python, por ejemplo: -m ai_evals_course.demos.ev_5_2 --live" }

Push-Location $repo
try {
    & $uv run --frozen python scripts/with_secrets.py --scope $Scope -- @PythonArgs
    $code = $LASTEXITCODE
}
finally {
    Pop-Location
}
exit $code
