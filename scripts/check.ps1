$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$env:UV_PYTHON = "C:\Users\rotci\AppData\Roaming\uv\python\cpython-3.12.12-windows-x86_64-none\python.exe"
$env:UV_PYTHON_DOWNLOADS = "never"
$env:UV_CACHE_DIR = Join-Path $repo ".cache\uv"
$env:PYTHONUTF8 = "1"
$uv = "C:\Users\rotci\.local\bin\uv.exe"
$python = $env:UV_PYTHON

Push-Location $repo
try {
    & $python scripts/heavy_exec.py $uv sync --frozen --group dev
    if ($LASTEXITCODE -ne 0) { throw "uv sync falló" }
    & $uv run --frozen ruff check .
    & $uv run --frozen pytest -m "not live and not vendor and not optional and not heavy and not gate"
    & $uv run --frozen python scripts/check_repeated_sentences.py
    & $uv run --frozen python scripts/validate_artifacts.py
}
finally {
    Pop-Location
}

