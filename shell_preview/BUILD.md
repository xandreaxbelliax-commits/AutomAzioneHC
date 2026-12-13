## Legacy ScontornoStudio setup

The PowerShell commands in this document are for the older ScontornoStudio
installation only. They are not part of AutomAzioneHC-Release and should not be
run to configure a release installation. The legacy preview registration is
per-user and does not require administrator rights. `Install-Preview.ps1`
verifies the ArcThumb DLL hash, registers the `.scontorno` thumbnail handler in
HKCU, and adds the feather overlay. It does not change the default app,
`UserChoice`, HKLM, ArcThumb global settings, or Windows thumbnail-provider
isolation. `Disinstalla anteprime.ps1` restores only values that still match the
legacy install; its snapshot is stored in `%LOCALAPPDATA%\ScontornoStudio`.

AutomAzioneHC uses `.aahc`. Its release pipeline is `../packaging/build-release.ps1`;
the generated installer bundles `RegistrationHelper.exe` and registers the
AutomAzioneHC ProgID, `.aahc` thumbnail handler, and badge per user. It registers
the app with Windows Open With for supported image formats and supplies the
thumbnail badge when AutomAzioneHC is selected as the image-file handler. It does
not set or change Windows' default-app choice. It records existing values and
restores only values it still owns at uninstall.
These actions are wired into the installer and still need a clean-profile
runtime test. The standalone `Install-AAHC-Preview.ps1` and
`Uninstall-AAHC-Preview.ps1` are legacy/manual recovery scripts, not the normal
release installation flow. The installer does not change `UserChoice` or set
AutomAzioneHC as the default application.

`Install-Native-System.ps1` and `Uninstall-Native-System.ps1` are legacy
machine-wide scripts and must not be used for either release setup.

## Legacy ScontornoStudio build commands

The commands below rebuild artifacts for ScontornoStudio only. AutomAzioneHC
Release uses the separate `../packaging/build-release.ps1` pipeline, which also
builds the per-user registration helper and creates the installer:

    powershell -ExecutionPolicy Bypass -File ..\packaging\build-release.ps1

Rebuilding the legacy launcher and refresh helper requires Windows PowerShell
and .NET Framework 4:

    & ..\.venv\Scripts\python.exe -c "import sys;sys.path.insert(0,'..');from project_preview import feather_icon;feather_icon().save('scontorno.ico',format='ICO',bitmap_format='bmp',sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])"
    & $env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /platform:x64 /win32icon:scontorno.ico /out:Refresh-Thumbnail.exe Refresh-Thumbnail.cs
    & $env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /platform:x64 /target:winexe /r:System.Windows.Forms.dll /win32icon:scontorno.ico '/out:../Scontorno Studio.exe' StudioLauncher.cs
    & $env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /platform:x64 /target:library /win32icon:scontorno.ico /out:ScontornoIcons.dll IconResource.cs

StudioLauncher passes file arguments directly to Python without a command shell.
Refresh-Thumbnail is a hidden, short-lived process: after a successful atomic save
of either `.scontorno` or `.aahc`, it refreshes Windows thumbnail cache entries
and notifies Explorer. Failures in thumbnail generation do not turn a completed
project save into a save error.
