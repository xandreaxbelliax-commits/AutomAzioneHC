# Checklist build e rilascio / Release build and publication checklist

Questa checklist riguarda la variante `AutomAzioneHC-Release`. Seguila per ogni nuova versione e conserva installer, risultato dei test e SHA-256 insieme alla candidata.

## Italiano

### Prima della build

- Verifica di essere nella cartella della variante Release e sul commit che vuoi distribuire; controlla che `VERSION.txt` contenga la versione prevista.
- Usa Windows x64, CPython 3.12 x64 con Tcl/Tk 8.6 e l’ambiente `.venv-release-312` gestito dagli script di packaging.
- **Compila fuori dal sandbox Codex**, in una sessione PowerShell Windows autorizzata. Dentro il sandbox `makensis.exe` può fallire con «Rilocazione della DLL del sistema non valida». In quel caso non riscaricare NSIS: avvia di nuovo l’intera pipeline fuori dal sandbox.
- NSIS richiesto: **3.13**. `packaging/prepare-nsis.ps1` verifica l’hash dell’archivio scaricato; la build controlla `makensis.exe /VERSION` e si ferma se la versione non è 3.13.

### Comando reale

Apri PowerShell fuori dal sandbox, spostati nella radice di `AutomAzioneHC-Release` e lancia:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\packaging\build-release.ps1
```

Il comando usa `python` dal `PATH` per preparare l’ambiente: deve risolvere a CPython 3.12 x64 con Tcl/Tk 8.6. Se hai più versioni installate, passa il percorso corretto:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\packaging\build-release.ps1 -PythonExe "C:\percorso\Python312\python.exe"
```

La pipeline verifica runtime e dipendenze, esegue l’intera suite `unittest`, prepara gli helper, crea il pacchetto PyInstaller e infine compila NSIS. Non ignorare gli errori o saltare i test per ottenere un installer.

### Dopo la build

- Controlla che esista `dist\AutomAzioneHC-Setup-<versione>.exe`, che non sia presente solo il file `.pending.exe` e che la build abbia stampato `SHA-256`.
- Ricalcola l’hash del file da distribuire e confrontalo con quello stampato dalla build:

```powershell
$version = (Get-Content .\VERSION.txt -Raw).Trim()
Get-FileHash ".\dist\AutomAzioneHC-Setup-$version.exe" -Algorithm SHA256
```

- Installa la candidata su un PC o profilo di prova. Controlla almeno selezione lingua iniziale, installazione, apertura dell’app, aggiornamento e disinstallazione; verifica che il disinstaller mantenga la lingua scelta e che i dati/progetti utente restino intatti.
- Prova anche i testi e l’impaginazione dell’installer nelle lingue supportate, incluse arabo e urdu con RTL, su un display Windows reale.

### Gate di pubblicazione

**Non caricare né pubblicare la candidata prima che i test automatici e le prove manuali siano completati e l’utente abbia dato approvazione esplicita alla candidata e al relativo SHA-256.** Una build riuscita da sola non equivale ad approvazione al rilascio.

## English

This checklist is for the `AutomAzioneHC-Release` variant. Follow it for every new version and keep the installer, test results, and SHA-256 with the candidate.

### Before building

- Confirm you are in the Release variant and on the commit intended for distribution; check that `VERSION.txt` contains the intended version.
- Use Windows x64, CPython 3.12 x64 with Tcl/Tk 8.6, and the `.venv-release-312` environment managed by the packaging scripts.
- **Build outside the Codex sandbox**, in an authorized Windows PowerShell session. Inside the sandbox, `makensis.exe` may fail with “Invalid system DLL relocation.” If it does, do not download NSIS again; rerun the full pipeline outside the sandbox.
- Required NSIS version: **3.13**. `packaging/prepare-nsis.ps1` verifies the downloaded archive hash; the build checks `makensis.exe /VERSION` and stops unless it is 3.13.

### Actual build command

Open PowerShell outside the sandbox, change to the `AutomAzioneHC-Release` root, and run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\packaging\build-release.ps1
```

The command uses `python` from `PATH` to prepare the environment; it must resolve to CPython 3.12 x64 with Tcl/Tk 8.6. If multiple Python versions are installed, pass the correct executable path:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\packaging\build-release.ps1 -PythonExe "C:\path\to\Python312\python.exe"
```

The pipeline checks the runtime and dependencies, runs the full `unittest` suite, prepares helper executables, creates the PyInstaller package, and then compiles NSIS. Do not ignore errors or skip tests to produce an installer.

### After building

- Confirm `dist\AutomAzioneHC-Setup-<version>.exe` exists, that the output is not only a `.pending.exe`, and that the build printed `SHA-256`.
- Recalculate the hash of the exact file to distribute and compare it with the build output:

```powershell
$version = (Get-Content .\VERSION.txt -Raw).Trim()
Get-FileHash ".\dist\AutomAzioneHC-Setup-$version.exe" -Algorithm SHA256
```

- Install the candidate on a test PC or profile. At minimum, check the initial language picker, installation, app launch, upgrade, and uninstall; verify the uninstaller retains the chosen language and user data/projects remain intact.
- Also inspect installer text and layout in the supported languages, including Arabic and Urdu RTL, on a real Windows display.

### Publication gate

**Do not upload or publish the candidate until automated tests and manual checks are complete and the user has explicitly approved the candidate and its SHA-256.** A successful build alone is not release approval.
