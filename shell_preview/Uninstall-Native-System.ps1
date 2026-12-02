$ErrorActionPreference='Stop'
$identity=[Security.Principal.WindowsIdentity]::GetCurrent()
if(-not ([Security.Principal.WindowsPrincipal]$identity).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){throw 'Serve la conferma di amministratore di Windows.'}
$relative='Software\Classes\CLSID\{0F4F5659-D383-4945-A534-01E1EED1D23F}'
$destination=Join-Path $env:ProgramFiles 'Scontorno Studio Preview'
$dll=Join-Path $destination 'arcthumb.dll'
$key=[Microsoft.Win32.Registry]::LocalMachine.OpenSubKey("$relative\InprocServer32")
if($null -ne $key){$registered=$key.GetValue('');$key.Close();if($registered -ne $dll){throw "Il componente è ora usato da un'altra installazione: conservato."}}
[Microsoft.Win32.Registry]::LocalMachine.DeleteSubKeyTree($relative,$false)
$iconBackupPath=Join-Path $PSScriptRoot 'machine-icon-backup.json'
if(Test-Path -LiteralPath $iconBackupPath){
    $backup=Get-Content -LiteralPath $iconBackupPath -Raw | ConvertFrom-Json -AsHashtable
    foreach($relative in $backup.Keys){$key=[Microsoft.Win32.Registry]::LocalMachine.CreateSubKey($relative);try{foreach($name in $backup[$relative].Keys){$value=$backup[$relative][$name];if($null -eq $value){$key.DeleteValue($name,$false)}else{$key.SetValue($name,[string]$value)}}}finally{$key.Close()}}
    Remove-Item -LiteralPath $iconBackupPath
}
foreach($name in @('arcthumb.dll','LICENSE-MIT','LICENSE-APACHE','scontorno.ico','ScontornoIcons.dll')){$file=Join-Path $destination $name;if(Test-Path -LiteralPath $file){Remove-Item -LiteralPath $file -Force}}
if((Test-Path -LiteralPath $destination) -and -not (Get-ChildItem -LiteralPath $destination -Force | Select-Object -First 1)){Remove-Item -LiteralPath $destination}
foreach($name in @('native-machine-backup.json','native-system-status.txt')){$file=Join-Path $PSScriptRoot $name;if(Test-Path -LiteralPath $file){Remove-Item -LiteralPath $file -Force}}
