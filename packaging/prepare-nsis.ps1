param(
    [string]$Destination = ""
)

$ErrorActionPreference = "Stop"
$releaseRoot = [System.IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
$toolsRoot = Join-Path $releaseRoot ".build-tools"
$archive = Join-Path $toolsRoot "nsis-3.13.zip"
$download = Join-Path $toolsRoot "nsis-3.13.zip.part"
$extractRoot = Join-Path $toolsRoot "nsis-3.13-extract"
if ([string]::IsNullOrWhiteSpace($Destination)) { $Destination = Join-Path $toolsRoot "nsis-3.13" }
$Destination = [System.IO.Path]::GetFullPath($Destination)
$rootPrefix = $releaseRoot.TrimEnd('\') + '\'
foreach ($path in @($toolsRoot, $archive, $download, $extractRoot, $Destination)) {
    $full = [System.IO.Path]::GetFullPath($path)
    if (-not $full.StartsWith($rootPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Percorso NSIS fuori dalla cartella release: $full"
    }
}

New-Item -ItemType Directory -Path $toolsRoot -Force | Out-Null
$url = "https://github.com/tauri-apps/binary-releases/releases/download/nsis-3.13/nsis-3.13.zip"
$expectedHash = "ba63dffc4410ee89193e1cb5a41989991bd77c61068da17e3156d136b7b0b3d8"
if (-not (Test-Path -LiteralPath $archive -PathType Leaf) -or
    (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expectedHash) {
    if (Test-Path -LiteralPath $download -PathType Leaf) { Remove-Item -LiteralPath $download -Force }
    Invoke-WebRequest -Uri $url -OutFile $download
    $actualHash = (Get-FileHash -LiteralPath $download -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualHash -ne $expectedHash) {
        Remove-Item -LiteralPath $download -Force
        throw "Hash NSIS 3.13 inatteso: $actualHash"
    }
    Move-Item -LiteralPath $download -Destination $archive -Force
}

if (Test-Path -LiteralPath $extractRoot) { Remove-Item -LiteralPath $extractRoot -Recurse -Force }
Expand-Archive -LiteralPath $archive -DestinationPath $extractRoot
$inner = Join-Path $extractRoot "nsis-3.13"
$compiler = Join-Path $inner "Bin\makensis.exe"
if (-not (Test-Path -LiteralPath $compiler -PathType Leaf)) {
    throw "NSIS 3.13 verificato, ma makensis.exe non è nell'archivio atteso."
}
if (Test-Path -LiteralPath $Destination) { Remove-Item -LiteralPath $Destination -Recurse -Force }
Move-Item -LiteralPath $inner -Destination $Destination
Remove-Item -LiteralPath $extractRoot -Recurse -Force
Write-Host "NSIS 3.13 preparato e verificato in $Destination"
