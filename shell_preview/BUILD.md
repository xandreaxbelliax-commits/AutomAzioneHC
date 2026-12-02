The end-user preview registration is per-user and does not require administrator
rights. From this directory, run `Install-Preview.ps1` in 64-bit Windows
PowerShell. It verifies the bundled ArcThumb DLL hash, registers the `.scontorno`
thumbnail handler in HKCU (including `SystemFileAssociations` so it works without
changing the file's default app), and adds the feather overlay. It does not
change the default app, `UserChoice`, HKLM, ArcThumb global settings, or Windows
thumbnail-provider isolation. The matching
`Disinstalla anteprime.ps1` restores only values that still match this install;
its snapshot is stored in `%LOCALAPPDATA%\ScontornoStudio`.

AutomAzioneHC projects use `.aahc`. After installing the legacy per-user preview
provider, run `Install-AAHC-Preview.ps1` from 64-bit Windows PowerShell to attach
the same thumbnail handler to `.aahc` and use `assets\automazionehc.ico` as its
Explorer badge. This adds only per-user thumbnail and overlay values: it does not
change the default app, `UserChoice`, HKLM, or the `.scontorno` registration.
`Uninstall-AAHC-Preview.ps1` restores the recorded per-user values. The current
installer must bundle and run this registration as part of the AutomAzioneHC
installation; see `../INSTALLER-REQUIREMENTS.md`.

`Install-Native-System.ps1` and `Uninstall-Native-System.ps1` are legacy
machine-wide scripts; do not use them for this per-user setup.

Build the launcher and refresh helper from this directory using Windows
PowerShell and .NET Framework 4:

    & ..\.venv\Scripts\python.exe -c "import sys;sys.path.insert(0,'..');from project_preview import feather_icon;feather_icon().save('scontorno.ico',format='ICO',bitmap_format='bmp',sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])"
    & $env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /platform:x64 /win32icon:scontorno.ico /out:Refresh-Thumbnail.exe Refresh-Thumbnail.cs
    & $env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /platform:x64 /target:winexe /r:System.Windows.Forms.dll /win32icon:scontorno.ico '/out:../Scontorno Studio.exe' StudioLauncher.cs
    & $env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /platform:x64 /target:library /win32icon:scontorno.ico /out:ScontornoIcons.dll IconResource.cs

StudioLauncher passes file arguments directly to Python without a command shell.
Refresh-Thumbnail is a hidden, short-lived process: after a successful atomic save
of either `.scontorno` or `.aahc`, it refreshes Windows thumbnail cache entries
and notifies Explorer. Failures in thumbnail generation do not turn a completed
project save into a save error.
