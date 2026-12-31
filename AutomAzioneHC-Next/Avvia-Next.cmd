@echo off
setlocal
if not exist "%~dp0target\release\Avvia-Next.exe" (
    echo Compila prima la versione Next con Compila-Next.cmd.
    pause
    exit /b 1
)
start "" "%~dp0target\release\Avvia-Next.exe" %*
exit /b 0
