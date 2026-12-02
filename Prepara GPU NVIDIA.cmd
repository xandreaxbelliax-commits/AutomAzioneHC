@echo off
cd /d "%~dp0"
set "PYTHONPATH=%~dp0packages"
echo I pacchetti GPU saranno installati solo nella cartella packages della variante.
"%~dp0.venv\Scripts\python.exe" -m pip install --target "%~dp0packages" --upgrade --force-reinstall torch torchvision --index-url https://download.pytorch.org/whl/cu128
if errorlevel 1 (
 echo Installazione non completata.
 pause
 exit /b 1
)
"%~dp0.venv\Scripts\python.exe" -c "import torch; print('GPU disponibile:',torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'Controlla driver NVIDIA e compatibilita della scheda.')"
pause
