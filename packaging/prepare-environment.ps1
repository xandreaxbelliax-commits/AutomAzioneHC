param(
    [string]$PythonExe = "python",
    [string]$EnvironmentDirectory = ".venv-release-312"
)

$ErrorActionPreference = "Stop"
$releaseRoot = [System.IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
if ([System.IO.Path]::IsPathRooted($EnvironmentDirectory)) {
    throw "L'ambiente Python deve restare dentro la variante Release."
}
$environmentRoot = [System.IO.Path]::GetFullPath((Join-Path $releaseRoot $EnvironmentDirectory))
$releasePrefix = $releaseRoot.TrimEnd('\') + '\'
if (-not $environmentRoot.StartsWith($releasePrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "L'ambiente Python deve restare dentro la variante Release."
}
$venvPython = Join-Path $environmentRoot "Scripts\python.exe"

Push-Location $releaseRoot
try {
    $versionText = & $PythonExe --version 2>&1
    if ($LASTEXITCODE -ne 0 -or $versionText -notmatch "Python 3\.12\.") {
        throw "Serve CPython 3.12 a 64 bit con Tcl/Tk 8.6 per preparare l'ambiente release. Rilevato: $versionText"
    }

    $sourceRuntimeCheck = Join-Path $releaseRoot "packaging\check_python_runtime.py"
    & $PythonExe -B $sourceRuntimeCheck
    if ($LASTEXITCODE -ne 0) { throw "Il runtime Python di build non è compatibile o contiene modifiche private." }

    if (-not (Test-Path -LiteralPath $venvPython)) {
        & $PythonExe -m venv $environmentRoot
        if ($LASTEXITCODE -ne 0) { throw "Creazione dell'ambiente virtuale non riuscita." }
    }

    & $venvPython -m pip install "pip==26.2.2"
    if ($LASTEXITCODE -ne 0) { throw "Aggiornamento pip non riuscito." }

    & $venvPython -m pip install --no-deps --index-url "https://download.pytorch.org/whl/cpu" -r requirements-torch-cpu-lock.txt
    if ($LASTEXITCODE -ne 0) { throw "Installazione dei wheel CPU di PyTorch non riuscita." }

    & $venvPython -m pip install -r requirements-lock.txt
    if ($LASTEXITCODE -ne 0) { throw "Installazione delle dipendenze runtime non riuscita." }

    & $venvPython -m pip check
    if ($LASTEXITCODE -ne 0) { throw "L'ambiente installato ha dipendenze incoerenti." }

    $releaseRuntimeCheck = Join-Path $releaseRoot "packaging\check_build_runtime.py"
    & $venvPython -B $releaseRuntimeCheck
    if ($LASTEXITCODE -ne 0) { throw "Verifica runtime/TkDnD/SSL fallita." }

    Write-Host "Ambiente AutomAzioneHC-Release pronto in $EnvironmentDirectory."
}
finally {
    Pop-Location
}
