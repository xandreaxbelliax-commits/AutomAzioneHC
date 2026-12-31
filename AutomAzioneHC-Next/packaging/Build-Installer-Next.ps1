param(
    [Parameter(Mandatory=$true)][string]$PythonExe,
    [Parameter(Mandatory=$true)][string]$PythonBase,
    [Parameter(Mandatory=$true)][string]$SitePackages,
    [Parameter(Mandatory=$true)][string]$ExtraSite,
    [Parameter(Mandatory=$true)][string]$Nsis,
    [Parameter(Mandatory=$true)][string]$VcRedist,
    [Parameter(Mandatory=$true)][string]$BuildRoot
)
$ErrorActionPreference = 'Stop'
$source = Split-Path -Parent $PSScriptRoot
$version = (Get-Content -Raw -LiteralPath (Join-Path $source 'VERSION.txt')).Trim()
$build = [System.IO.Path]::GetFullPath($BuildRoot)
if (Test-Path -LiteralPath $build) { throw 'BuildRoot must be a new directory.' }
$signature = Get-AuthenticodeSignature -LiteralPath $VcRedist
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'Microsoft Corporation') {
    throw 'The VC++ redistributable must have a valid Microsoft signature.'
}
New-Item -ItemType Directory -Path $build | Out-Null
$target = Join-Path $build 'cargo-target'
$stage = Join-Path $build 'stage'
$manifest = Join-Path $build 'uninstall.nsh'
$dist = Join-Path $source 'dist'
New-Item -ItemType Directory -Path $dist -Force | Out-Null
$setup = Join-Path $dist "AutomAzioneHC-Next-Setup-$version.exe"
if (Test-Path -LiteralPath $setup) { throw "Installer already exists: $setup" }
& cargo build --release --locked --bins --manifest-path (Join-Path $source 'rust_ui_prototype\Cargo.toml') --target-dir $target
if ($LASTEXITCODE -ne 0) { throw 'Rust build failed.' }
& $PythonExe -B (Join-Path $PSScriptRoot 'prepare-portable.py') --source $source --python-base $PythonBase --site-packages $SitePackages --extra-site $ExtraSite --rust-bin (Join-Path $target 'release') --stage $stage
if ($LASTEXITCODE -ne 0) { throw 'Portable runtime preparation failed.' }
& (Join-Path $PSScriptRoot 'Build-Shell-Integration.ps1') -Stage $stage -Build $build
foreach ($language in @('it', 'en')) {
    $noticeName = if ($language -eq 'en') { 'THIRD_PARTY_NOTICES_EN.md' } else { 'THIRD_PARTY_NOTICES.md' }
    & (Join-Path $stage 'python/python.exe') -B (Join-Path $PSScriptRoot 'collect_notices.py') --language $language --output (Join-Path $stage $noticeName)
    if ($LASTEXITCODE -ne 0) { throw 'Dependency notices generation failed.' }
}
& $PythonExe -B (Join-Path $PSScriptRoot 'make-uninstall-manifest.py') $stage $manifest
if ($LASTEXITCODE -ne 0) { throw 'Uninstall manifest generation failed.' }
& $Nsis "/DAPP_VERSION=$version" "/DSTAGE_DIR=$stage" "/DSETUP_OUT=$setup" "/DUNINSTALL_MANIFEST=$manifest" "/DVC_REDIST=$VcRedist" "/DICON_FILE=$(Join-Path $source 'packaging\automazionehc.ico')" (Join-Path $PSScriptRoot 'NextSetup.nsi')
if ($LASTEXITCODE -ne 0) { throw 'NSIS compilation failed.' }
Write-Host "Installer: $setup"
Get-FileHash -LiteralPath $setup -Algorithm SHA256
