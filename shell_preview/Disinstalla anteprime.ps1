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
$expectedNativePath = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot 'native\arcthumb.dll'))
$expectedExePath = [System.IO.Path]::GetFullPath((Join-Path (Split-Path $PSScriptRoot -Parent) 'Scontorno Studio.exe'))

if (-not $env:LOCALAPPDATA) {
    throw 'LOCALAPPDATA is unavailable; no registry values were changed.'
}
$backupDirectory = Join-Path $env:LOCALAPPDATA 'ScontornoStudio'
$backupPath = Join-Path $backupDirectory 'shell-preview-registration-v1.json'
if (-not (Test-Path -LiteralPath $backupPath -PathType Leaf)) {
    throw 'The new per-user backup was not found; no registry values were changed.'
}
try {
    $backup = Get-Content -LiteralPath $backupPath -Raw | ConvertFrom-Json
}
catch {
    throw 'The new per-user backup is malformed; no registry values were changed.'
}

if ($backup.SchemaVersion -ne 1 -or
    $backup.Extension -cne $extension -or
    $backup.ClassId -cne $classId -or
    $backup.HandlerId -cne $handlerId -or
    $backup.ProgId -cne $progId -or
    $backup.NativeSha256 -cne $expectedDllSha256 -or
    $backup.OfficialInstallerSha256 -cne $officialInstallerSha256 -or
    $backup.OfficialTagCommit -cne $officialTagCommit -or
    $backup.NativePath -ine $expectedNativePath -or
    $backup.ExePath -ine $expectedExePath -or
    $backup.OverlayValue -cne ([string]$backup.ExePath + ',-32512')) {
    throw 'The new per-user backup is not a supported Scontorno Studio registration; no registry values were changed.'
}

$inprocPath = 'Software\Classes\CLSID\' + $classId + '\InprocServer32'
$extensionRoot = 'Software\Classes\' + $extension
$shellExRoot = $extensionRoot + '\ShellEx'
$handlerPath = $shellExRoot + '\' + $handlerId
$systemAssociationRoot = 'Software\Classes\SystemFileAssociations\' + $extension
$systemAssociationShellExRoot = $systemAssociationRoot + '\ShellEx'
$systemAssociationHandlerPath = $systemAssociationShellExRoot + '\' + $handlerId
$progIdPath = 'Software\Classes\' + $progId
$clsidRoot = 'Software\Classes\CLSID\' + $classId

$expectedWrites = @(
    [pscustomobject]@{ Group = 'ComServer'; Path = $inprocPath; Name = ''; Kind = 'String'; Value = [string]$backup.NativePath },
    [pscustomobject]@{ Group = 'ComServer'; Path = $inprocPath; Name = 'ThreadingModel'; Kind = 'String'; Value = 'Apartment' },
    [pscustomobject]@{ Group = 'ThumbnailHandler'; Path = $handlerPath; Name = ''; Kind = 'String'; Value = $classId },
    [pscustomobject]@{ Group = 'ThumbnailHandler'; Path = $systemAssociationHandlerPath; Name = ''; Kind = 'String'; Value = $classId },
    [pscustomobject]@{ Group = 'TypeOverlay'; Path = $progIdPath; Name = 'TypeOverlay'; Kind = 'String'; Value = [string]$backup.OverlayValue },
    [pscustomobject]@{ Group = 'TypeOverlay'; Path = $systemAssociationRoot; Name = 'TypeOverlay'; Kind = 'String'; Value = [string]$backup.OverlayValue }
)
if (@($backup.Writes).Count -ne $expectedWrites.Count) {
    throw 'The new per-user backup write list is incomplete; no registry values were changed.'
}
foreach ($expected in $expectedWrites) {
    $found = @($backup.Writes | Where-Object {
        $_.Group -ceq $expected.Group -and
        $_.Path -ceq $expected.Path -and
        $_.Name -ceq $expected.Name -and
        $_.Kind -ceq $expected.Kind -and
        $_.Value -ceq $expected.Value
    })
    if ($found.Count -ne 1) {
        throw 'The new per-user backup write list is invalid; no registry values were changed.'
    }
}

$expectedEntries = @(
    [pscustomobject]@{ Path = $clsidRoot; Names = @() },
    [pscustomobject]@{ Path = $inprocPath; Names = @('', 'ThreadingModel') },
    [pscustomobject]@{ Path = $extensionRoot; Names = @() },
    [pscustomobject]@{ Path = $shellExRoot; Names = @() },
    [pscustomobject]@{ Path = $handlerPath; Names = @('') },
    [pscustomobject]@{ Path = $systemAssociationRoot; Names = @('TypeOverlay') },
    [pscustomobject]@{ Path = $systemAssociationShellExRoot; Names = @() },
    [pscustomobject]@{ Path = $systemAssociationHandlerPath; Names = @('') },
    [pscustomobject]@{ Path = $progIdPath; Names = @('TypeOverlay') }
)
if (@($backup.Entries).Count -ne $expectedEntries.Count) {
    throw 'The new per-user backup key list is incomplete; no registry values were changed.'
}
foreach ($expected in $expectedEntries) {
    $matches = @($backup.Entries | Where-Object { $_.Path -ceq $expected.Path })
    if ($matches.Count -ne 1) {
        throw 'The new per-user backup key list is invalid; no registry values were changed.'
    }
    $entry = $matches[0]
    $savedNames = @($entry.Values | ForEach-Object { [string]$_.Name })
    if ($savedNames.Count -ne $expected.Names.Count) {
        throw 'The new per-user backup snapshot is incomplete; no registry values were changed.'
    }
    foreach ($name in $expected.Names) {
        if ($savedNames -cnotcontains $name) {
            throw 'The new per-user backup snapshot is invalid; no registry values were changed.'
        }
    }
    foreach ($saved in @($entry.Values)) {
        if ($saved.Exists -and ($saved.Kind -cne 'String' -or $saved.Value -isnot [string])) {
            throw 'The new per-user backup contains an unsupported value type; no registry values were changed.'
        }
    }
}

$userHive = [Microsoft.Win32.Registry]::CurrentUser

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

function Get-PreviousValue {
    param(
        [object]$Backup,
        [string]$Path,
        [string]$Name
    )

    foreach ($entry in @($Backup.Entries)) {
        if ($entry.Path -ceq $Path) {
            foreach ($value in @($entry.Values)) {
                if ($value.Name -ceq $Name) {
                    return $value
                }
            }
        }
    }
    return $null
}

function Set-UserStringValue {
    param(
        [string]$Path,
        [string]$Name,
        [string]$Value
    )

    $key = $userHive.CreateSubKey($Path)
    if ($null -eq $key) {
        throw "Unable to restore HKCU\$Path."
    }
    try {
        $key.SetValue($Name, $Value, [Microsoft.Win32.RegistryValueKind]::String)
    }
    finally {
        $key.Close()
    }
}

function Remove-InstalledValue {
    param([object]$Write)

    $state = Get-RegistryValueState -Hive $userHive -Path $Write.Path -Name $Write.Name
    if (-not $state.Exists -or
        $state.Kind -cne $Write.Kind -or
        -not [string]::Equals([string]$state.Value, [string]$Write.Value, [StringComparison]::Ordinal)) {
        Write-Output ("Preserved changed value: HKCU\{0} [{1}]" -f $Write.Path, $(if ($Write.Name -eq '') { '(Default)' } else { $Write.Name }))
        return
    }

    $previous = Get-PreviousValue -Backup $backup -Path $Write.Path -Name $Write.Name
    if ($null -ne $previous -and $previous.Exists) {
        Set-UserStringValue -Path $Write.Path -Name $Write.Name -Value ([string]$previous.Value)
        Write-Output ("Restored previous value: HKCU\{0} [{1}]" -f $Write.Path, $(if ($Write.Name -eq '') { '(Default)' } else { $Write.Name }))
        return
    }

    $key = $userHive.OpenSubKey($Write.Path, $true)
    if ($null -ne $key) {
        try {
            $key.DeleteValue($Write.Name, $false)
        }
        finally {
            $key.Close()
        }
    }
    Write-Output ("Removed installed value: HKCU\{0} [{1}]" -f $Write.Path, $(if ($Write.Name -eq '') { '(Default)' } else { $Write.Name }))
}

$serverWrites = @($expectedWrites | Where-Object { $_.Group -ceq 'ComServer' })
$serverStillMatches = $true
foreach ($write in $serverWrites) {
    $state = Get-RegistryValueState -Hive $userHive -Path $write.Path -Name $write.Name
    if (-not $state.Exists -or
        $state.Kind -cne $write.Kind -or
        -not [string]::Equals([string]$state.Value, [string]$write.Value, [StringComparison]::Ordinal)) {
        $serverStillMatches = $false
    }
}
if ($serverStillMatches) {
    foreach ($write in $serverWrites) {
        Remove-InstalledValue -Write $write
    }
}
else {
    Write-Output 'Preserved the COM server slot because at least one of its values changed after installation.'
}
foreach ($write in @($expectedWrites | Where-Object { $_.Group -cne 'ComServer' })) {
    Remove-InstalledValue -Write $write
}

function Remove-EmptyUserKey {
    param([string]$Path)

    $key = $userHive.OpenSubKey($Path, $false)
    if ($null -eq $key) {
        return
    }
    $isEmpty = @($key.GetValueNames()).Count -eq 0 -and @($key.GetSubKeyNames()).Count -eq 0
    $key.Close()
    if ($isEmpty) {
        $userHive.DeleteSubKey($Path, $false)
    }
}

foreach ($entry in @($backup.Entries | Sort-Object { ($_.Path -split '\\').Count } -Descending)) {
    if (-not $entry.KeyExisted) {
        Remove-EmptyUserKey -Path $entry.Path
    }
}

$archivePath = Join-Path $backupDirectory ('shell-preview-registration-removed-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '-' + [Guid]::NewGuid().ToString('N') + '.json')
[System.IO.File]::Move($backupPath, $archivePath)
Write-Output 'Per-user .scontorno registration removal complete. HKLM, default app and UserChoice were not changed.'
Write-Output ('Backup archived at: ' + $archivePath)
