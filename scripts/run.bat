@echo off
REM Start PDFForge (Windows). Prefer project .venv; fall back to global Python.
setlocal EnableExtensions
cd /d "%~dp0.."

set "VENV_PY=.venv\Scripts\python.exe"
set "PY_EXE="
set "PY_ARGS="
set "ENV_LABEL="

if exist "%VENV_PY%" (
  set "PY_EXE=%VENV_PY%"
  set "ENV_LABEL=project .venv"
  goto :have_python
)

echo Project .venv not found at %CD%\.venv
echo Falling back to global Python...
echo.

where py >nul 2>&1
if not errorlevel 1 (
  set "PY_EXE=py"
  set "PY_ARGS=-3"
  set "ENV_LABEL=global (py -3)"
  goto :have_python
)

where python >nul 2>&1
if not errorlevel 1 (
  set "PY_EXE=python"
  set "ENV_LABEL=global (python)"
  goto :have_python
)

echo No Python found.
echo Create a project venv ^(recommended^):
echo   python -m venv .venv
echo   .venv\Scripts\python.exe -m pip install -r requirements.txt
echo Or install Python and ensure it is on PATH.
goto :fail

:have_python
echo Using %ENV_LABEL%: %PY_EXE% %PY_ARGS%

"%PY_EXE%" %PY_ARGS% -c "import importlib.util,sys; needed=[('PySide6','PySide6'),('pymupdf','PyMuPDF'),('PIL','Pillow')]; missing=[p for m,p in needed if importlib.util.find_spec(m) is None]; print('Missing dependencies: '+', '.join(missing)) if missing else None; sys.exit(2 if missing else 0)"
if errorlevel 1 (
  echo.
  echo Dependencies are incomplete. Install with:
  if exist "%VENV_PY%" (
    echo   .venv\Scripts\python.exe -m pip install -r requirements.txt
  ) else (
    echo   python -m venv .venv
    echo   .venv\Scripts\python.exe -m pip install -r requirements.txt
    echo Or into the current global env:
    echo   %PY_EXE% %PY_ARGS% -m pip install -r requirements.txt
  )
  goto :fail
)

"%PY_EXE%" %PY_ARGS% main.py %*
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" goto :fail_rc
exit /b 0

:fail
echo.
pause
exit /b 1

:fail_rc
echo.
echo PDFForge exited with code %RC%.
pause
exit /b %RC%
