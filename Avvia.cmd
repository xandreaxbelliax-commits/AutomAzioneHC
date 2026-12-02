@echo off
setlocal
cd /d "%~dp0"
set "PYTHONW_EXE=%~dp0.venv\Scripts\pythonw.exe"
set "SCONTORNO_MODELS_DIR=%~dp0..\ScontornoStudio\models"
set "PYTHONPATH=%~dp0packages"
if not exist "%PYTHONW_EXE%" (
  echo Ambiente Python della variante non trovato.
  pause
  exit /b 1
)
start "" "%PYTHONW_EXE%" "%~dp0app.py" %*
endlocal
