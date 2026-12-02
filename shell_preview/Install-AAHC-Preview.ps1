#requires -version 5.1
[CmdletBinding(SupportsShouldProcess=$true)]
param()

$ErrorActionPreference = 'Stop'
if (-not [Environment]::Is64BitProcess) {
    throw 'Run this script from 64-bit Windows PowerShell.'
}

$extension = '.aahc'
$classId = '{0F4F5659-D383-4945-A534-01E1EED1D23F}'
$handlerId = '{e357fccd-a995-4576-b01f-234630154e96}'
$expectedDllSha256 = 'C7BED8E30DCBC6A7FE8B8DC47C3B7CC445D4A6CC4CA792E523C7D1DC0A3C0865'
$iconPath = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\assets\automazionehc.ico'))
$overlayValue = $iconPath + ',0'

if (-not $env:LOCALAPPDATA) { throw 'LOCALAPPDATA is unavailable.' }
if (-not (Test-Path -LiteralPath $iconPath -PathType Leaf)) { throw "AutomAzioneHC icon not found: $iconPath" }

# Reuse the verified per-user ArcThumb COM provider installed for legacy projects.
# This extension-only registration does not change the default app or UserChoice.
$userHive = [Microsoft.Win32.Registry]::CurrentUser
$inprocPath = 'Software\Classes\CLSID\' + $classId + '\InprocServer32'
$inprocKey = $userHive.OpenSubKey($inprocPath, $false)
if ($null -eq $inprocKey) { throw 'The existing per-user thumbnail provider is not installed; install the legacy preview provider first.' }
try {
    $nativePath = [string]$inprocKey.GetValue('', $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
    $threadingModel = [string]$inprocKey.GetValue('ThreadingModel', '')
}
finally { $inprocKey.Close() }
if (-not $nativePath -or -not (Test-Path -LiteralPath $nativePath -PathType Leaf)) { throw 'The registered thumbnail provider DLL is missing.' }
if ($threadingModel -cne 'Apartment') { throw 'The registered thumbnail provider has an unexpected threading model.' }
$actualDllSha256 = (Get-FileHash -LiteralPath $nativePath -Algorithm SHA256).Hash.ToUpperInvariant()
if ($actualDllSha256 -cne $expectedDllSha256) { throw 'The registered thumbnail provider is not the verified ArcThumb build.' }

$extensionRoot = 'Software\Classes\' + $extension
$shellExRoot = $extensionRoot + '\ShellEx'
$handlerPath = $shellExRoot + '\' + $handlerId
$systemAssociationRoot = 'Software\Classes\SystemFileAssociations\' + $extension
$systemAssociationShellExRoot = $systemAssociationRoot + '\ShellEx'
$systemAssociationHandlerPath = $systemAssociationShellExRoot + '\' + $handlerId
$writes = @(
    [pscustomobject]@{ Path = $handlerPath; Name = ''; Value = $classId },
    [pscustomobject]@{ Path = $systemAssociationHandlerPath; Name = ''; Value = $classId },
    [pscustomobject]@{ Path = $systemAssociationRoot; Name = 'TypeOverlay'; Value = $overlayValue }
)
$entrySpecs = @(
    [pscustomobject]@{ Path = $extensionRoot; Names = @() },
    [pscustomobject]@{ Path = $shellExRoot; Names = @() },
    [pscustomobject]@{ Path = $handlerPath; Names = @('') },
    [pscustomobject]@{ Path = $systemAssociationRoot; Names = @('TypeOverlay') },
    [pscustomobject]@{ Path = $systemAssociationShellExRoot; Names = @() },
    [pscustomobject]@{ Path = $systemAssociationHandlerPath; Names = @('') }
)

function Get-RegistryValueState([string]$Path, [string]$Name) {
    $key = $userHive.OpenSubKey($Path, $false)
    if ($null -eq $key) { return [pscustomobject]@{ Exists = $false; Kind = ''; Value = $null } }
    try {
        if (@($key.GetValueNames()) -cnotcontains $Name) { return [pscustomobject]@{ Exists = $false; Kind = ''; Value = $null } }
        return [pscustomobject]@{
            Exists = $true
            Kind = $key.GetValueKind($Name).ToString()
            Value = $key.GetValue($Name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        }
    }
    finally { $key.Close() }
}

function Set-UserStringValue([string]$Path, [string]$Name, [string]$Value) {
    $key = $userHive.CreateSubKey($Path)
    if ($null -eq $key) { throw "Unable to create HKCU\$Path." }
    try { $key.SetValue($Name, $Value, [Microsoft.Win32.RegistryValueKind]::String) }
    finally { $key.Close() }
}

if ($WhatIfPreference) {
    foreach ($write in $writes) {
        [void]$PSCmdlet.ShouldProcess("HKCU:\$($write.Path)", "Set $($write.Name) to $($write.Value)")
    }
    return
}

$backupDirectory = Join-Path $env:LOCALAPPDATA 'AutomAzioneHC'
$backupPath = Join-Path $backupDirectory 'aahc-thumbnail-registration-v1.json'
if (Test-Path -LiteralPath $backupPath -PathType Leaf) {
    try { $backup = Get-Content -LiteralPath $backupPath -Raw | ConvertFrom-Json }
    catch { throw 'The AutomAzioneHC preview backup is malformed; no values were changed.' }
    if ($backup.SchemaVersion -ne 1 -or $backup.Extension -cne $extension -or
        $backup.ClassId -cne $classId -or $backup.HandlerId -cne $handlerId -or
        $backup.IconPath -ine $iconPath -or @($backup.Writes).Count -ne $writes.Count -or
        @($backup.Entries).Count -ne $entrySpecs.Count) {
        throw 'The existing AutomAzioneHC preview backup belongs to another registration; no values were changed.'
    }
    foreach ($write in $writes) {
        if (@($backup.Writes | Where-Object { $_.Path -ceq $write.Path -and $_.Name -ceq $write.Name -and $_.Value -ceq $write.Value }).Count -ne 1) {
            throw 'The AutomAzioneHC preview backup is incomplete; no values were changed.'
        }
    }
    foreach ($spec in $entrySpecs) {
        $matches = @($backup.Entries | Where-Object { $_.Path -ceq $spec.Path })
        if ($matches.Count -ne 1) { throw 'The AutomAzioneHC preview backup key list is invalid; no values were changed.' }
        $savedNames = @($matches[0].Values | ForEach-Object { [string]$_.Name })
        if ($savedNames.Count -ne $spec.Names.Count) { throw 'The AutomAzioneHC preview backup snapshot is incomplete; no values were changed.' }
        foreach ($name in $spec.Names) {
            if ($savedNames -cnotcontains $name) { throw 'The AutomAzioneHC preview backup snapshot is invalid; no values were changed.' }
        }
        foreach ($saved in @($matches[0].Values)) {
            if ($saved.Exists -and ($saved.Kind -cne 'String' -or $saved.Value -isnot [string])) {
                throw 'The AutomAzioneHC preview backup contains an unsupported value; no values were changed.'
            }
        }
    }
}
else {
    foreach ($write in $writes) {
        $current = Get-RegistryValueState $write.Path $write.Name
        if ($current.Exists -and ($current.Kind -cne 'String' -or $current.Value -cne $write.Value)) {
            throw "Conflicting per-user preview registration at HKCU\$($write.Path); no values were changed."
        }
    }
    $entries = @()
    foreach ($spec in $entrySpecs) {
        $key = $userHive.OpenSubKey($spec.Path, $false)
        $keyExisted = $null -ne $key
        if ($null -ne $key) { $key.Close() }
        $values = @()
        foreach ($name in $spec.Names) {
            $state = Get-RegistryValueState $spec.Path $name
            $values += [pscustomobject]@{ Name = $name; Exists = [bool]$state.Exists; Kind = $state.Kind; Value = $state.Value }
        }
        $entries += [pscustomobject]@{ Path = $spec.Path; KeyExisted = [bool]$keyExisted; Values = $values }
    }
    if (-not (Test-Path -LiteralPath $backupDirectory -PathType Container)) { New-Item -ItemType Directory -Path $backupDirectory | Out-Null }
    $backup = [pscustomobject]@{
        SchemaVersion = 1; Extension = $extension; ClassId = $classId; HandlerId = $handlerId
        IconPath = $iconPath; CreatedUtc = [DateTime]::UtcNow.ToString('o'); Entries = $entries; Writes = $writes
    }
    $temporaryPath = Join-Path $backupDirectory ('aahc-thumbnail-registration-' + [Guid]::NewGuid().ToString('N') + '.tmp')
    try {
        $backup | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $temporaryPath -Encoding UTF8
        [System.IO.File]::Move($temporaryPath, $backupPath)
    }
    finally { if (Test-Path -LiteralPath $temporaryPath -PathType Leaf) { Remove-Item -LiteralPath $temporaryPath -Force } }
}

foreach ($write in $writes) {
    if ($PSCmdlet.ShouldProcess("HKCU:\$($write.Path)", "Set $($write.Name) to $($write.Value)")) {
        Set-UserStringValue $write.Path $write.Name $write.Value
    }
}
if (-not ('AutomAzioneHCShellNotify' -as [type])) {
    Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public static class AutomAzioneHCShellNotify { [DllImport("shell32.dll", EntryPoint="SHChangeNotify")] public static extern void Notify(uint eventId, uint flags, IntPtr item1, IntPtr item2); }'
}
if ($PSCmdlet.ShouldProcess('Windows Explorer', 'Refresh file associations and thumbnail providers')) {
    [AutomAzioneHCShellNotify]::Notify(0x08000000, 0, [IntPtr]::Zero, [IntPtr]::Zero)
}
'Per-user .aahc thumbnails are registered. The default app and UserChoice were not changed.'
