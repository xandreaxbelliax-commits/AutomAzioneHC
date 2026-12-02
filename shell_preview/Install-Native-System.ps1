$ErrorActionPreference='Stop'
$identity=[Security.Principal.WindowsIdentity]::GetCurrent()
if(-not ([Security.Principal.WindowsPrincipal]$identity).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){throw 'Serve la conferma di amministratore di Windows.'}
$classId='{0F4F5659-D383-4945-A534-01E1EED1D23F}'
$relative="Software\Classes\CLSID\$classId"
$destination=Join-Path $env:ProgramFiles 'Scontorno Studio Preview'
$dll=Join-Path $destination 'arcthumb.dll'
$expected='C7BED8E30DCBC6A7FE8B8DC47C3B7CC445D4A6CC4CA792E523C7D1DC0A3C0865'
$source=Join-Path $PSScriptRoot 'native\arcthumb.dll'
if((Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash -ne $expected){throw 'Il componente nativo non corrisponde alla versione verificata.'}
$backupPath=Join-Path $PSScriptRoot 'native-machine-backup.json'
if(-not (Test-Path -LiteralPath $backupPath)){
    $existing=[Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($relative)
    if($null -ne $existing){$existing.Close();throw 'ArcThumb è già registrato nel sistema: installazione interrotta per conservarlo.'}
    @{classId=$classId;original=$null;destination=$destination} | ConvertTo-Json | Set-Content -LiteralPath $backupPath -Encoding UTF8
}
New-Item -ItemType Directory -Path $destination -Force | Out-Null
foreach($name in @('arcthumb.dll','LICENSE-MIT','LICENSE-APACHE')){
    $inputFile=Join-Path $PSScriptRoot "native\$name";$outputFile=Join-Path $destination $name
    if((Test-Path -LiteralPath $outputFile) -and (Get-FileHash -LiteralPath $inputFile).Hash -eq (Get-FileHash -LiteralPath $outputFile).Hash){continue}
    Copy-Item -LiteralPath $inputFile -Destination $outputFile -Force
}
if((Get-FileHash -LiteralPath $dll -Algorithm SHA256).Hash -ne $expected){throw 'Verifica della copia non riuscita.'}
$key=[Microsoft.Win32.Registry]::LocalMachine.CreateSubKey($relative)
try{$key.SetValue('','Scontorno Studio thumbnails')}finally{$key.Close()}
$key=[Microsoft.Win32.Registry]::LocalMachine.CreateSubKey("$relative\InprocServer32")
try{$key.SetValue('',$dll);$key.SetValue('ThreadingModel','Apartment')}finally{$key.Close()}
'Componente nativo installato con isolamento di Windows invariato.' | Set-Content -LiteralPath (Join-Path $PSScriptRoot 'native-system-status.txt') -Encoding UTF8
$iconBackupPath=Join-Path $PSScriptRoot 'machine-icon-backup.json'
$iconBackup=if(Test-Path -LiteralPath $iconBackupPath){Get-Content -LiteralPath $iconBackupPath -Raw | ConvertFrom-Json -AsHashtable}else{@{}}
$values=@{}
foreach($extension in @('.scontorno')){
    $values["Software\Classes\SystemFileAssociations\$extension"]=@{TypeOverlay=(Join-Path $destination 'ScontornoIcons.dll')+',-32512'}
}
foreach($program in @('ScontornoStudio.Project','Applications\Avvia Scontorno Studio.cmd')){
    $values["Software\Classes\$program"]=@{TypeOverlay=(Join-Path $destination 'ScontornoIcons.dll')+',-32512'}
    $values["Software\Classes\$program\Application"]=@{ApplicationIcon=(Join-Path $destination 'scontorno.ico')+',0';ApplicationName='Scontorno Studio'}
}
foreach($relative in $values.Keys){
    if(-not $iconBackup.ContainsKey($relative)){$iconBackup[$relative]=@{}}
    $key=[Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($relative)
    foreach($name in $values[$relative].Keys){if(-not $iconBackup[$relative].ContainsKey($name)){$iconBackup[$relative][$name]=if($null -ne $key){$key.GetValue($name)}else{$null}}}
    if($null -ne $key){$key.Close()}
}
$iconBackup | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $iconBackupPath -Encoding UTF8
foreach($name in @('scontorno.ico','ScontornoIcons.dll')){Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination (Join-Path $destination $name) -Force}
foreach($relative in $values.Keys){$key=[Microsoft.Win32.Registry]::LocalMachine.CreateSubKey($relative);try{foreach($name in $values[$relative].Keys){$key.SetValue($name,[string]$values[$relative][$name])}}finally{$key.Close()}}
