#requires -version 5.1
$ErrorActionPreference = 'Stop'

if (-not [Environment]::Is64BitProcess) {
    throw 'Run this script from 64-bit Windows PowerShell.'
}

$extension = '.scontorno'
$classId = '{0F4F5659-D383-4945-A534-01E1EED1D23F}'
$handlerId = '{e357fccd-a995-4576-b01f-234630154e96}'
$progId = 'ScontornoStudio.Project'
$expectedDllSha256 = 'C7BED8E30DCBC6A7FE8B8DC47C3B7CC445D4A6CC4CA792E523C7D1DC0A3C0865'
$officialInstallerSha256 = 'A7C8D9438BEC90AAB87BD67B7C77B4A93EA4CBF79BABAFE8462D3F912309147E'
$officialTagCommit = '197537f832d2b880b063bf41d1e9beb08888a365'
$nativePath = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot 'native\arcthumb.dll'))
$exePath = [System.IO.Path]::GetFullPath((Join-Path (Split-Path $PSScriptRoot -Parent) 'Scontorno Studio.exe'))
$overlayValue = $exePath + ',-32512'

if (-not (Test-Path -LiteralPath $nativePath -PathType Leaf)) {
    throw 'ArcThumb DLL not found in shell_preview\native.'
}
if (-not (Test-Path -LiteralPath $exePath -PathType Leaf)) {
    throw 'Scontorno Studio.exe not found beside shell_preview.'
}
$actualDllSha256 = (Get-FileHash -LiteralPath $nativePath -Algorithm SHA256).Hash.ToUpperInvariant()
if ($actualDllSha256 -cne $expectedDllSha256) {
    throw 'ArcThumb DLL SHA-256 does not match the verified v0.12.0 package.'
}

$userHive = [Microsoft.Win32.Registry]::CurrentUser
$machineHive = [Microsoft.Win32.Registry]::LocalMachine
$clsidRoot = 'Software\Classes\CLSID\' + $classId
$inprocPath = $clsidRoot + '\InprocServer32'
$extensionRoot = 'Software\Classes\' + $extension
$shellExRoot = $extensionRoot + '\ShellEx'
$handlerPath = $shellExRoot + '\' + $handlerId
$systemAssociationRoot = 'Software\Classes\SystemFileAssociations\' + $extension
$systemAssociationShellExRoot = $systemAssociationRoot + '\ShellEx'
$systemAssociationHandlerPath = $systemAssociationShellExRoot + '\' + $handlerId
$progIdPath = 'Software\Classes\' + $progId

function Get-RegistryValueState {
    param(
        [Microsoft.Win32.RegistryKey]$Hive,
        [string]$Path,
        [string]$Name
    )

    $key = $Hive.OpenSubKey($Path, $false)
    if ($null -eq $key) {
        return [pscustomobject]@{ Exists = $false; Kind = ''; Value = $null }
    }
    try {
        if (@($key.GetValueNames()) -notcontains $Name) {
            return [pscustomobject]@{ Exists = $false; Kind = ''; Value = $null }
        }
        $value = $key.GetValue(
            $Name,
            $null,
            [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames
        )
        return [pscustomobject]@{
            Exists = $true
            Kind = $key.GetValueKind($Name).ToString()
            Value = $value
        }
    }
    finally {
        $key.Close()
    }
}

function Assert-CompatibleValue {
    param(
        [Microsoft.Win32.RegistryKey]$Hive,
        [string]$HiveName,
        [string]$Path,
        [string]$Name,
        [string]$Expected
    )

    $state = Get-RegistryValueState -Hive $Hive -Path $Path -Name $Name
    if (-not $state.Exists) {
        return
    }
    $matches = $state.Kind -eq 'String' -and
        [string]::Equals([string]$state.Value, $Expected, [StringComparison]::OrdinalIgnoreCase)
    if (-not $matches) {
        $valueName = if ($Name -eq '') { '(Default)' } else { $Name }
        throw "Conflicting registration at $HiveName\$Path [$valueName]; no values were changed."
    }
}

function Assert-CompatibleClassTree {
    param(
        [Microsoft.Win32.RegistryKey]$Hive,
        [string]$HiveName
    )

    $root = $Hive.OpenSubKey($clsidRoot, $false)
    if ($null -eq $root) {
        return
    }
    try {
        if (@($root.GetValueNames()).Count -ne 0) {
            throw "Conflicting CLSID registration at $HiveName\$clsidRoot; no values were changed."
        }
        $children = @($root.GetSubKeyNames())
        if ($children.Count -gt 1 -or ($children.Count -eq 1 -and $children[0] -cne 'InprocServer32')) {
            throw "Conflicting CLSID registration at $HiveName\$clsidRoot; no values were changed."
        }
    }
    finally {
        $root.Close()
    }

    $server = $Hive.OpenSubKey($inprocPath, $false)
    if ($null -ne $server) {
        try {
            if (@($server.GetSubKeyNames()).Count -ne 0) {
                throw "Unexpected CLSID subkeys at $HiveName\$inprocPath; no values were changed."
            }
            $allowedValues = @('', 'ThreadingModel')
            foreach ($name in @($server.GetValueNames())) {
                if ($allowedValues -cnotcontains $name) {
                    throw "Unexpected CLSID value at $HiveName\$inprocPath; no values were changed."
                }
            }
        }
        finally {
            $server.Close()
        }
    }
}

$progIdKey = $userHive.OpenSubKey($progIdPath, $false)
if ($null -eq $progIdKey) {
    throw 'HKCU ProgID ScontornoStudio.Project is missing; refusing to create or replace it.'
}
$progIdKey.Close()

$checks = @(
    [pscustomobject]@{ Path = $inprocPath; Name = ''; Expected = $nativePath },
    [pscustomobject]@{ Path = $inprocPath; Name = 'ThreadingModel'; Expected = 'Apartment' },
    [pscustomobject]@{ Path = $handlerPath; Name = ''; Expected = $classId },
    [pscustomobject]@{ Path = $systemAssociationHandlerPath; Name = ''; Expected = $classId },
    [pscustomobject]@{ Path = $progIdPath; Name = 'TypeOverlay'; Expected = $overlayValue },
    [pscustomobject]@{ Path = $systemAssociationRoot; Name = 'TypeOverlay'; Expected = $overlayValue }
)
Assert-CompatibleClassTree -Hive $userHive -HiveName 'HKCU'
Assert-CompatibleClassTree -Hive $machineHive -HiveName 'HKLM'
foreach ($check in $checks) {
    Assert-CompatibleValue -Hive $userHive -HiveName 'HKCU' -Path $check.Path -Name $check.Name -Expected $check.Expected
    Assert-CompatibleValue -Hive $machineHive -HiveName 'HKLM' -Path $check.Path -Name $check.Name -Expected $check.Expected
}

function New-BackupEntry {
    param(
        [string]$Path,
        [string[]]$ValueNames
    )

    $key = $userHive.OpenSubKey($Path, $false)
    $keyExisted = $null -ne $key
    if ($null -ne $key) {
        $key.Close()
    }

    $values = @()
    foreach ($name in $ValueNames) {
        $state = Get-RegistryValueState -Hive $userHive -Path $Path -Name $name
        $values += [pscustomobject]@{
            Name = $name
            Exists = [bool]$state.Exists
            Kind = $state.Kind
            Value = $state.Value
        }
    }
    return [pscustomobject]@{
        Path = $Path
        KeyExisted = [bool]$keyExisted
        Values = $values
    }
}

$writes = @(
    [pscustomobject]@{ Group = 'ComServer'; Path = $inprocPath; Name = ''; Kind = 'String'; Value = $nativePath },
    [pscustomobject]@{ Group = 'ComServer'; Path = $inprocPath; Name = 'ThreadingModel'; Kind = 'String'; Value = 'Apartment' },
    [pscustomobject]@{ Group = 'ThumbnailHandler'; Path = $handlerPath; Name = ''; Kind = 'String'; Value = $classId },
    [pscustomobject]@{ Group = 'ThumbnailHandler'; Path = $systemAssociationHandlerPath; Name = ''; Kind = 'String'; Value = $classId },
    [pscustomobject]@{ Group = 'TypeOverlay'; Path = $progIdPath; Name = 'TypeOverlay'; Kind = 'String'; Value = $overlayValue },
    [pscustomobject]@{ Group = 'TypeOverlay'; Path = $systemAssociationRoot; Name = 'TypeOverlay'; Kind = 'String'; Value = $overlayValue }
)

function Assert-BackupMatchesThisInstall {
    param([object]$Backup)

    if ($Backup.SchemaVersion -ne 1 -or
        $Backup.Extension -cne $extension -or
        $Backup.ClassId -cne $classId -or
        $Backup.HandlerId -cne $handlerId -or
        $Backup.ProgId -cne $progId -or
        $Backup.NativePath -ine $nativePath -or
        $Backup.NativeSha256 -cne $expectedDllSha256 -or
        $Backup.OfficialInstallerSha256 -cne $officialInstallerSha256 -or
        $Backup.OfficialTagCommit -cne $officialTagCommit -or
        $Backup.ExePath -ine $exePath -or
        $Backup.OverlayValue -ine $overlayValue) {
        throw 'The per-user backup belongs to a different or unsupported registration; no values were changed.'
    }

    if (@($Backup.Writes).Count -ne $writes.Count -or @($Backup.Entries).Count -ne 9) {
        throw 'The per-user backup is incomplete; no values were changed.'
    }
    foreach ($expected in $writes) {
        $found = @($Backup.Writes | Where-Object {
            $_.Group -ceq $expected.Group -and
            $_.Path -ceq $expected.Path -and
            $_.Name -ceq $expected.Name -and
            $_.Kind -ceq $expected.Kind -and
            $_.Value -ceq $expected.Value
        })
        if ($found.Count -ne 1) {
            throw 'The per-user backup write list is invalid; no values were changed.'
        }
    }

    $expectedPaths = @(
        $clsidRoot, $inprocPath, $extensionRoot, $shellExRoot, $handlerPath,
        $systemAssociationRoot, $systemAssociationShellExRoot,
        $systemAssociationHandlerPath, $progIdPath
    )
    foreach ($path in $expectedPaths) {
        if (@($Backup.Entries | Where-Object { $_.Path -ceq $path }).Count -ne 1) {
            throw 'The per-user backup key list is invalid; no values were changed.'
        }
    }
}

if (-not $env:LOCALAPPDATA) {
    throw 'LOCALAPPDATA is unavailable; cannot create a per-user backup.'
}
$backupDirectory = Join-Path $env:LOCALAPPDATA 'ScontornoStudio'
$backupPath = Join-Path $backupDirectory 'shell-preview-registration-v1.json'
if (Test-Path -LiteralPath $backupPath -PathType Leaf) {
    try {
        $backup = Get-Content -LiteralPath $backupPath -Raw | ConvertFrom-Json
    }
    catch {
        throw 'The new per-user backup is malformed; no values were changed.'
    }
    Assert-BackupMatchesThisInstall -Backup $backup
}
else {
    if (-not (Test-Path -LiteralPath $backupDirectory -PathType Container)) {
        New-Item -ItemType Directory -Path $backupDirectory | Out-Null
    }

    $entrySpecs = @(
        [pscustomobject]@{ Path = $clsidRoot; ValueNames = @() },
        [pscustomobject]@{ Path = $inprocPath; ValueNames = @('', 'ThreadingModel') },
        [pscustomobject]@{ Path = $extensionRoot; ValueNames = @() },
        [pscustomobject]@{ Path = $shellExRoot; ValueNames = @() },
        [pscustomobject]@{ Path = $handlerPath; ValueNames = @('') },
        [pscustomobject]@{ Path = $systemAssociationRoot; ValueNames = @('TypeOverlay') },
        [pscustomobject]@{ Path = $systemAssociationShellExRoot; ValueNames = @() },
        [pscustomobject]@{ Path = $systemAssociationHandlerPath; ValueNames = @('') },
        [pscustomobject]@{ Path = $progIdPath; ValueNames = @('TypeOverlay') }
    )
    $entries = @()
    foreach ($spec in $entrySpecs) {
        $entries += New-BackupEntry -Path $spec.Path -ValueNames $spec.ValueNames
    }
    $backup = [pscustomobject]@{
        SchemaVersion = 1
        CreatedUtc = [DateTime]::UtcNow.ToString('o')
        Extension = $extension
        ClassId = $classId
        HandlerId = $handlerId
        ProgId = $progId
        NativePath = $nativePath
        NativeSha256 = $expectedDllSha256
        OfficialInstallerSha256 = $officialInstallerSha256
        OfficialTagCommit = $officialTagCommit
        ExePath = $exePath
        OverlayValue = $overlayValue
        Entries = $entries
        Writes = $writes
    }
    Assert-BackupMatchesThisInstall -Backup $backup

    $temporaryPath = Join-Path $backupDirectory ('shell-preview-registration-' + [Guid]::NewGuid().ToString('N') + '.tmp')
    try {
        $backup | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $temporaryPath -Encoding UTF8
        [System.IO.File]::Move($temporaryPath, $backupPath)
    }
    finally {
        if (Test-Path -LiteralPath $temporaryPath -PathType Leaf) {
            Remove-Item -LiteralPath $temporaryPath -Force
        }
    }
}

function Set-UserStringValue {
    param(
        [string]$Path,
        [string]$Name,
        [string]$Value
    )

    $key = $userHive.CreateSubKey($Path)
    if ($null -eq $key) {
        throw "Unable to create HKCU\$Path."
    }
    try {
        $key.SetValue($Name, $Value, [Microsoft.Win32.RegistryValueKind]::String)
    }
    finally {
        $key.Close()
    }
}

Set-UserStringValue -Path $inprocPath -Name '' -Value $nativePath
Set-UserStringValue -Path $inprocPath -Name 'ThreadingModel' -Value 'Apartment'
Set-UserStringValue -Path $handlerPath -Name '' -Value $classId
Set-UserStringValue -Path $systemAssociationHandlerPath -Name '' -Value $classId
Set-UserStringValue -Path $progIdPath -Name 'TypeOverlay' -Value $overlayValue
Set-UserStringValue -Path $systemAssociationRoot -Name 'TypeOverlay' -Value $overlayValue

if (-not ('ScontornoShellNotify' -as [type])) {
    Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public static class ScontornoShellNotify { [DllImport("shell32.dll", EntryPoint="SHChangeNotify")] public static extern void Notify(uint eventId, uint flags, IntPtr item1, IntPtr item2); }'
}
[ScontornoShellNotify]::Notify(0x08000000, 0, [IntPtr]::Zero, [IntPtr]::Zero)

'Per-user .scontorno thumbnail registration is ready. Default app and UserChoice were not changed.'
