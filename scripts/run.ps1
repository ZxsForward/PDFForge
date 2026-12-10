# Start PDFForge with the project virtualenv (Windows).
# Usage: .\scripts\run.ps1
$ErrorActionPreference = "Stop"

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

$python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "找不到 $python 。请先执行: python -m venv .venv ; .\.venv\Scripts\python.exe -m pip install -r requirements.txt"
}

& $python (Join-Path $Root "main.py") @args
exit $LASTEXITCODE
