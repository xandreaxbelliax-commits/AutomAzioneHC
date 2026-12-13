# Release build and publication gates: see ../RELEASE-BUILD-CHECKLIST.md.
param(
    [string]$PythonExe = "python",
    [string]$EnvironmentDirectory = ".venv-release-312",
    [switch]$SkipEnvironmentSetup
)

$ErrorActionPreference = "Stop"
$releaseRoot = [System.IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
if ([System.IO.Path]::IsPathRooted($EnvironmentDirectory)) {
    throw "L'ambiente Python deve restare dentro la variante Release."
}
$environmentRoot = [System.IO.Path]::GetFullPath((Join-Path $releaseRoot $EnvironmentDirectory))
$python = Join-Path $environmentRoot "Scripts\python.exe"
$pyinstaller = Join-Path $environmentRoot "Scripts\pyinstaller.exe"
$csc = Join-Path $env:WINDIR "Microsoft.NET\Framework64\v4.0.30319\csc.exe"
$stage = Join-Path $releaseRoot "dist\AutomAzioneHC"
$work = Join-Path $releaseRoot "build"
$version = (Get-Content -LiteralPath (Join-Path $releaseRoot "VERSION.txt") -Raw).Trim()
$setupOutput = Join-Path $releaseRoot "dist\AutomAzioneHC-Setup-$version.exe"
$setupPending = Join-Path $releaseRoot "dist\AutomAzioneHC-Setup-$version.pending.exe"
$qrImage = Join-Path $releaseRoot "packaging\paypal-support-qr-padded.bmp"
$vcRedist = Join-Path $releaseRoot "packaging\redistributables\vc_redist.x64.exe"
$vcRedistExpectedSha256 = "9C02C9ED120F671B900E6B9471D890E3B2414117A7E53F4AE2E855466FA2B7C9"
$vcRedistExpectedVersion = "14.52.37029.0"

$NsisExe = Join-Path $releaseRoot ".build-tools\nsis-3.13\Bin\makensis.exe"

function Assert-WithinRelease([string]$candidate) {
    $full = [System.IO.Path]::GetFullPath($candidate)
    $prefix = $releaseRoot.TrimEnd('\') + '\'
    if (-not $full.StartsWith($prefix, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Percorso di build fuori dalla variante release: $full"
    }
    return $full
}

function Invoke-Checked([string]$Executable, [string[]]$CommandArgs, [string]$Failure) {
    & $Executable @CommandArgs
    if ($LASTEXITCODE -ne 0) { throw "$Failure (exit code $LASTEXITCODE)" }
}

Push-Location $releaseRoot
try {
    $environmentRoot = Assert-WithinRelease $environmentRoot
    & (Join-Path $releaseRoot "packaging\prepare-nsis.ps1")
    Write-Host "Promemoria Codex: avviare questa build fuori sandbox. In sandbox makensis può fallire con Rilocazione della DLL del sistema non valida; NSIS verificato non va riscaricato."
    try { $nsisVersion = & $NsisExe /VERSION }
    catch { throw "NSIS non riesce ad avviarsi: $($_.Exception.Message). In Codex, se compare 'Rilocazione della DLL del sistema non valida', rilanciare l'intera build fuori sandbox; l'archivio NSIS è già verificato e non va riscaricato." }
    if ($LASTEXITCODE -ne 0 -or $nsisVersion -notmatch "3\.13") {
        throw "È richiesto NSIS 3.13 avviabile; rilevato: $nsisVersion"
    }
    if (-not $SkipEnvironmentSetup) {
        & (Join-Path $releaseRoot "packaging\prepare-environment.ps1") -PythonExe $PythonExe -EnvironmentDirectory $EnvironmentDirectory
    }
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw "Ambiente Python non trovato: $python" }
    $buildRuntimeCheck = Join-Path $releaseRoot "packaging\check_build_runtime.py"
    Invoke-Checked $python @("-B", $buildRuntimeCheck) "Runtime Python/TkDnD/SSL non compatibile."
    if ($SkipEnvironmentSetup) { Invoke-Checked $python @("-m", "pip", "check") "Ambiente Python preesistente incoerente." }
    if (-not (Test-Path -LiteralPath $csc -PathType Leaf)) { throw "Compiler C# .NET Framework 4 non trovato: $csc" }
    if (-not (Test-Path -LiteralPath $vcRedist -PathType Leaf)) { throw "Redistributable Visual C++ ufficiale mancante: $vcRedist" }
    $vcRedist = Assert-WithinRelease $vcRedist
    $vcRedistHash = (Get-FileHash -LiteralPath $vcRedist -Algorithm SHA256).Hash
    $vcRedistSignature = Get-AuthenticodeSignature -LiteralPath $vcRedist
    $vcRedistVersion = (Get-Item -LiteralPath $vcRedist).VersionInfo.ProductVersion
    if ($vcRedistHash -ne $vcRedistExpectedSha256 -or $vcRedistVersion -ne $vcRedistExpectedVersion -or
        $vcRedistSignature.Status -ne "Valid" -or $vcRedistSignature.SignerCertificate.Subject -notmatch "Microsoft Corporation") {
        throw "Il redistributable Visual C++ non corrisponde al pacchetto Microsoft verificato (firma, versione o SHA-256 diversi)."
    }

    $previewExe = Join-Path $releaseRoot "shell_preview\Refresh-Thumbnail.exe"
    Invoke-Checked $csc @("/nologo", "/platform:x64", "/target:winexe", "/r:System.Drawing.dll", "/r:System.IO.Compression.dll", "/win32icon:$releaseRoot\assets\automazionehc.ico", "/out:$previewExe", (Join-Path $releaseRoot "shell_preview\Refresh-Thumbnail.cs")) "Build dell'helper miniature fallita."

    $registrationExe = Join-Path $releaseRoot "shell_preview\RegistrationHelper.exe"
    Invoke-Checked $csc @("/nologo", "/platform:x64", "/target:winexe", "/r:System.Runtime.Serialization.dll", "/out:$registrationExe", (Join-Path $releaseRoot "shell_preview\RegistrationHelper.cs")) "Build dell'helper registrazioni Windows fallita."

    Invoke-Checked $python @("-m", "pip", "install", "-r", (Join-Path $releaseRoot "packaging\requirements-build-lock.txt")) "Installazione degli strumenti di build fallita."
    Invoke-Checked $python @("-m", "pip", "check") "L'ambiente build ha dipendenze incoerenti."
    Invoke-Checked $python @("packaging\collect_notices.py", "--output", "THIRD_PARTY_NOTICES.md",
        "--additional-license-file", (Join-Path $releaseRoot ".build-tools\nsis-3.13\COPYING"),
        "--additional-license-file", (Join-Path $releaseRoot "packaging\licenses\photocraft-brush-presets-mit.txt")) "Generazione degli avvisi delle dipendenze fallita."
    Invoke-Checked $python @("-B", "-m", "unittest", "discover", "-s", "tests") "Test della variante Release falliti."

    $work = Assert-WithinRelease $work
    $stage = Assert-WithinRelease $stage
    $setupPending = Assert-WithinRelease $setupPending
    $qrImage = Assert-WithinRelease $qrImage
    if (-not (Test-Path -LiteralPath $qrImage -PathType Leaf)) { throw "QR PayPal per la pagina facoltativa dell'installer non trovato: $qrImage" }
    foreach ($target in @($work, $stage, $setupPending)) {
        $target = Assert-WithinRelease $target
        if (Test-Path -LiteralPath $target) { Remove-Item -LiteralPath $target -Recurse -Force }
    }

    Invoke-Checked $pyinstaller @("--clean", "--noconfirm", "--distpath", (Join-Path $releaseRoot "dist"), "--workpath", $work, (Join-Path $releaseRoot "packaging\AutomAzioneHC.spec")) "Build PyInstaller fallita."
    if (-not (Test-Path -LiteralPath (Join-Path $stage "AutomAzioneHC.exe") -PathType Leaf)) { throw "Build incompleta: eseguibile principale assente." }

    $uninstallManifest = Join-Path $work "uninstall_manifest.nsh"
    Invoke-Checked $python @("-B", "installer_manifest.py", "--stage", $stage, "--output", $uninstallManifest) "Generazione del manifest del disinstaller fallita."

    $bundledFfmpeg = Get-ChildItem -LiteralPath $stage -Recurse -File -Filter "ffmpeg*.exe"
    if ($bundledFfmpeg) { throw "Build bloccata: trovato un eseguibile FFmpeg incluso: $($bundledFfmpeg[0].FullName)" }
    $bundledOpenCvFfmpeg = Get-ChildItem -LiteralPath $stage -Recurse -File -Filter "opencv_videoio_ffmpeg*.dll"
    if ($bundledOpenCvFfmpeg) { throw "Build bloccata: trovato il plugin FFmpeg LGPL di OpenCV, escluso perché non usato: $($bundledOpenCvFfmpeg[0].FullName)" }
    $modelExtensions = @(".onnx", ".safetensors", ".pth", ".pt", ".ckpt", ".gguf", ".param", ".bin")
    $bundledModels = Get-ChildItem -LiteralPath $stage -Recurse -File | Where-Object { $modelExtensions -contains $_.Extension.ToLowerInvariant() }
    if ($bundledModels) { throw "Build bloccata: il pacchetto contiene un peso o file modello: $($bundledModels[0].FullName)" }

    Invoke-Checked $NsisExe @("/DAPP_VERSION=$version", "/DSTAGE_DIR=$stage", "/DSETUP_OUT=$setupPending", "/DINSTALL_MANIFEST=$uninstallManifest", "/DQR_IMAGE=$qrImage", "/DVC_REDIST_FILE=$vcRedist", (Join-Path $releaseRoot "packaging\AutomAzioneHC.nsi")) "Compilazione dell'installer NSIS fallita."
    if (-not (Test-Path -LiteralPath $setupPending -PathType Leaf)) { throw "Installer non creato: $setupPending" }
    Move-Item -LiteralPath $setupPending -Destination $setupOutput -Force
    $setupHash = (Get-FileHash -LiteralPath $setupOutput -Algorithm SHA256).Hash

    Write-Host "Release pronta: $setupOutput"
    Write-Host "SHA-256: $setupHash"
}
finally {
    Pop-Location
}
