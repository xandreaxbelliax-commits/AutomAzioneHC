param(
    [Parameter(Mandatory=$true)][string]$Stage,
    [Parameter(Mandatory=$true)][string]$Build
)
$ErrorActionPreference = 'Stop'
$shell = Join-Path $PSScriptRoot 'shell'
$arc = Join-Path $shell 'arcthumb.dll'
if ((Get-FileHash -LiteralPath $arc -Algorithm SHA256).Hash -ne 'C7BED8E30DCBC6A7FE8B8DC47C3B7CC445D4A6CC4CA792E523C7D1DC0A3C0865') {
    throw 'ArcThumb hash mismatch.'
}
$compiler = (Get-Command cl.exe -ErrorAction Stop).Source
$destination = Join-Path $Stage 'shell'
New-Item -ItemType Directory -Force $destination | Out-Null
Push-Location $Build
try {
    & $compiler /nologo /LD /MT /O2 /EHsc (Join-Path $shell 'NextThumbnail.cpp') /FeNextThumbnail.dll /link /NOLOGO ("/DEF:" + (Join-Path $shell 'NextThumbnail.def'))
    if ($LASTEXITCODE -ne 0) { throw 'Thumbnail adapter compilation failed.' }
    Copy-Item -LiteralPath (Join-Path $Build 'NextThumbnail.dll') -Destination $destination -Force
    Copy-Item -LiteralPath $arc -Destination $destination -Force
} finally {
    Pop-Location
}
