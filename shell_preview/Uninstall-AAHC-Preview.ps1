#requires -version 5.1
$ErrorActionPreference = 'Stop'
if (-not [Environment]::Is64BitProcess) { throw 'Run this script from 64-bit Windows PowerShell.' }
if (-not $env:LOCALAPPDATA) { throw 'LOCALAPPDATA is unavailable.' }

$classId = '{0F4F5659-D383-4945-A534-01E1EED1D23F}'
$handlerId = '{e357fccd-a995-4576-b01f-234630154e96}'
$iconPath = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\assets\automazionehc.ico'))
$extensionRoot = 'Software\Classes\.aahc'
$handlerPath = $extensionRoot + '\ShellEx\' + $handlerId
$systemAssociationRoot = 'Software\Classes\SystemFileAssociations\.aahc'
$systemAssociationHandlerPath = $systemAssociationRoot + '\ShellEx\' + $handlerId
$expectedWrites = @(
    [pscustomobject]@{ Path = $handlerPath; Name = ''; Value = $classId },
    [pscustomobject]@{ Path = $systemAssociationHandlerPath; Name = ''; Value = $classId },
    [pscustomobject]@{ Path = $systemAssociationRoot; Name = 'TypeOverlay'; Value = $iconPath + ',0' }
)
$expectedEntries = @(
    [pscustomobject]@{ Path = $extensionRoot; Names = @() },
    [pscustomobject]@{ Path = $extensionRoot + '\ShellEx'; Names = @() },
    [pscustomobject]@{ Path = $handlerPath; Names = @('') },
    [pscustomobject]@{ Path = $systemAssociationRoot; Names = @('TypeOverlay') },
    [pscustomobject]@{ Path = $systemAssociationRoot + '\ShellEx'; Names = @() },
    [pscustomobject]@{ Path = $systemAssociationHandlerPath; Names = @('') }
)
$expectedPaths = @($expectedEntries | ForEach-Object { $_.Path })
$backupPath = Join-Path (Join-Path $env:LOCALAPPDATA 'AutomAzioneHC') 'aahc-thumbnail-registration-v1.json'
if (-not (Test-Path -LiteralPath $backupPath -PathType Leaf)) { throw 'AutomAzioneHC preview backup not found; no registry values were changed.' }
try { $backup = Get-Content -LiteralPath $backupPath -Raw | ConvertFrom-Json }
catch { throw 'The AutomAzioneHC preview backup is malformed; no registry values were changed.' }
if ($backup.SchemaVersion -ne 1 -or $backup.Extension -cne '.aahc' -or $backup.ClassId -cne $classId -or
    $backup.HandlerId -cne $handlerId -or $backup.IconPath -ine $iconPath -or
    @($backup.Writes).Count -ne $expectedWrites.Count -or @($backup.Entries).Count -ne $expectedPaths.Count) {
    throw 'The AutomAzioneHC preview backup is not supported; no registry values were changed.'
}
foreach ($expected in $expectedWrites) {
    if (@($backup.Writes | Where-Object { $_.Path -ceq $expected.Path -and $_.Name -ceq $expected.Name -and $_.Value -ceq $expected.Value }).Count -ne 1) {
        throw 'The AutomAzioneHC preview backup write list is invalid; no registry values were changed.'
    }
}
foreach ($expected in $expectedEntries) {
    $matches = @($backup.Entries | Where-Object { $_.Path -ceq $expected.Path })
    if ($matches.Count -ne 1) {
        throw 'The AutomAzioneHC preview backup key list is invalid; no registry values were changed.'
    }
    $savedNames = @($matches[0].Values | ForEach-Object { [string]$_.Name })
    if ($savedNames.Count -ne $expected.Names.Count) { throw 'The AutomAzioneHC preview backup snapshot is incomplete; no values were changed.' }
    foreach ($name in $expected.Names) {
        if ($savedNames -cnotcontains $name) { throw 'The AutomAzioneHC preview backup snapshot is invalid; no values were changed.' }
    }
    foreach ($saved in @($matches[0].Values)) {
        if ($saved.Exists -and ($saved.Kind -cne 'String' -or $saved.Value -isnot [string])) {
            throw 'The AutomAzioneHC preview backup contains an unsupported value; no values were changed.'
        }
    }
}

$userHive = [Microsoft.Win32.Registry]::CurrentUser
function Get-RegistryValueState([string]$Path, [string]$Name) {
    $key = $userHive.OpenSubKey($Path, $false)
    if ($null -eq $key) { return [pscustomobject]@{ Exists = $false; Kind = ''; Value = $null } }
    try {
        if (@($key.GetValueNames()) -cnotcontains $Name) { return [pscustomobject]@{ Exists = $false; Kind = ''; Value = $null } }
        return [pscustomobject]@{ Exists = $true; Kind = $key.GetValueKind($Name).ToString(); Value = $key.GetValue($Name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames) }
    }
    finally { $key.Close() }
}

# Refuse to overwrite values changed by another installation after this setup.
foreach ($write in $backup.Writes) {
    $state = Get-RegistryValueState ([string]$write.Path) ([string]$write.Name)
    if (-not $state.Exists -or $state.Kind -cne 'String' -or $state.Value -cne [string]$write.Value) {
        throw "Preview registration at HKCU\$($write.Path) changed since installation; no values were changed."
    }
}

foreach ($entry in $backup.Entries) {
    foreach ($saved in $entry.Values) {
        $path = [string]$entry.Path
        $name = [string]$saved.Name
        if ($saved.Exists) {
            $key = $userHive.CreateSubKey($path)
            if ($null -eq $key) { throw "Unable to restore HKCU\$path." }
            try { $key.SetValue($name, [string]$saved.Value, [Microsoft.Win32.RegistryValueKind]::String) }
            finally { $key.Close() }
        }
        else {
            $key = $userHive.OpenSubKey($path, $true)
            if ($null -ne $key) {
                try { $key.DeleteValue($name, $false) }
                finally { $key.Close() }
            }
        }
    }
}

foreach ($entry in @($backup.Entries | Where-Object { -not $_.KeyExisted } | Sort-Object { $_.Path.Length } -Descending)) {
    $key = $userHive.OpenSubKey([string]$entry.Path, $false)
    if ($null -eq $key) { continue }
    try { $empty = @($key.GetValueNames()).Count -eq 0 -and @($key.GetSubKeyNames()).Count -eq 0 }
    finally { $key.Close() }
    if ($empty) { $userHive.DeleteSubKey([string]$entry.Path, $false) }
}
Remove-Item -LiteralPath $backupPath -Force
if (-not ('AutomAzioneHCShellNotify' -as [type])) {
    Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public static class AutomAzioneHCShellNotify { [DllImport("shell32.dll", EntryPoint="SHChangeNotify")] public static extern void Notify(uint eventId, uint flags, IntPtr item1, IntPtr item2); }'
}
[AutomAzioneHCShellNotify]::Notify(0x08000000, 0, [IntPtr]::Zero, [IntPtr]::Zero)
'Per-user .aahc thumbnail registration was restored.'
