# Start PDFForge (Windows). Prefer project .venv; fall back to global Python.
# Usage: .\scripts\run.ps1
$ErrorActionPreference = "Stop"

function Wait-IfInteractive {
    if ([Environment]::UserInteractive) {
        Write-Host ""
        Read-Host "Press Enter to exit"
    }
}

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

$venvPython = Join-Path $Root ".venv\Scripts\python.exe"
$pythonExe = $null
$pythonArgs = @()
$envLabel = $null

if (Test-Path $venvPython) {
    $pythonExe = $venvPython
    $envLabel = "project .venv"
} else {
    Write-Host "Project .venv not found at $(Join-Path $Root '.venv')"
    Write-Host "Falling back to global Python..."
    Write-Host ""

    $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        $pythonExe = $pyLauncher.Source
        $pythonArgs = @("-3")
        $envLabel = "global (py -3)"
    } else {
        $pythonCmd = Get-Command python -ErrorAction SilentlyContinue
        if ($pythonCmd) {
            $pythonExe = $pythonCmd.Source
            $envLabel = "global (python)"
        }
    }
}

if (-not $pythonExe) {
    Write-Host "No Python found."
    Write-Host "Create a project venv (recommended):"
    Write-Host "  python -m venv .venv"
    Write-Host "  .\.venv\Scripts\python.exe -m pip install -r requirements.txt"
    Write-Host "Or install Python and ensure it is on PATH."
    Wait-IfInteractive
    exit 1
}

Write-Host ("Using {0}: {1} {2}" -f $envLabel, $pythonExe, ($pythonArgs -join " ")).Trim()

$depCheck = "import importlib.util,sys; needed=[('PySide6','PySide6'),('pymupdf','PyMuPDF'),('PIL','Pillow')]; missing=[p for m,p in needed if importlib.util.find_spec(m) is None]; print('Missing dependencies: '+', '.join(missing)) if missing else None; sys.exit(2 if missing else 0)"
& $pythonExe @pythonArgs -c $depCheck
if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "Dependencies are incomplete. Install with:"
    if (Test-Path $venvPython) {
        Write-Host "  .\.venv\Scripts\python.exe -m pip install -r requirements.txt"
    } else {
        Write-Host "  python -m venv .venv"
        Write-Host "  .\.venv\Scripts\python.exe -m pip install -r requirements.txt"
        $pipCmd = ('"{0}" {1} -m pip install -r requirements.txt' -f $pythonExe, ($pythonArgs -join " ")).Trim()
        Write-Host "Or into the current global env:"
        Write-Host ("  " + $pipCmd)
    }
    Wait-IfInteractive
    exit 1
}

& $pythonExe @pythonArgs (Join-Path $Root "main.py") @args
$rc = $LASTEXITCODE
if ($rc -ne 0) {
    Write-Host ""
    Write-Host "PDFForge exited with code $rc."
    Wait-IfInteractive
}
exit $rc
