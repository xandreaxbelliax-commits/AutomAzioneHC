@echo off
setlocal
cd /d "%~dp0"
set "PYTHONW_EXE=%~dp0.venv-release-312\Scripts\pythonw.exe"
set "PYTHONPATH=%~dp0packages"
if not exist "%PYTHONW_EXE%" (
  echo Ambiente Python della variante non trovato.
  pause
  exit /b 1
)
start "" "%PYTHONW_EXE%" "%~dp0app.py" %*
endlocal
