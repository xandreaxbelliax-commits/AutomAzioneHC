# Windows installer and verification status

[Italiano](INSTALLER-REQUIREMENTS.md) · [English](INSTALLER-REQUIREMENTS_EN.md)

## Package 0.1.13

- File: `AutomAzioneHC-Setup-0.1.13.exe`.
- Size: 313,456,289 bytes.
- SHA-256: `2800B23E4403E0677DDEA1C815D154AEBACC619B8C20DBE6E2E62872B70F0AE6`.
- Built with PyInstaller and NSIS 3.13; all 341 automated tests passed. No portable package is distributed for this version.
- The package includes the application and license notices, but not AI models or optional engines. The app downloads them only after an explicit request.

## Installing the application

- Supported system: Windows 10 or 11, 64-bit.
- Setup offers all 11 app languages. The main installation and uninstall screens are also translated into Bengali and Urdu; uncommon NSIS prompts and error details may still appear in English.
- The installer asks which application language to use, then lets you choose the destination folder, whether to create a Desktop shortcut and whether to launch the app when setup finishes.
- The app language can also be changed later from the **Language** menu. Existing user settings and projects are preserved when updating.
- The optional donation page appears before the GPL-3.0-or-later license.
- If the required Microsoft Visual C++ runtime is missing or outdated, Windows may ask permission to install it. Uninstalling AutomAzioneHC does not remove this shared runtime.
- The `.aahc` file association is registered for the current user; setup does not silently change the Windows default app. Existing `.scontorno` projects remain supported.
- User projects and personal data are not included in the installer. Uninstall removes only application files and preserves user projects.

## Build requirements

- Windows x64, CPython 3.12 x64 with Tcl/Tk 8.6.
- Runtime and build dependencies are pinned in `requirements-lock.txt`, `requirements-torch-cpu-lock.txt` and the `packaging/` configuration.
- NSIS 3.13 is needed only to build setup; end users do not need NSIS.
- Prepare the environment with `packaging/prepare-environment.ps1`, then run `packaging/build-release.ps1`.
- **Codex on Windows:** run `build-release.ps1` outside the sandbox. Inside the sandbox, `makensis.exe` may stop with “Invalid system DLL relocation”; outside it, `makensis /VERSION` starts normally. Do not download NSIS again.
- The build checks that AI models, user data and the unused OpenCV LGPL FFmpeg plugin are not bundled.

## Verification and limits

The 0.1.13 source build and installer completed, and all 341 automated tests passed. The installer was not reinstalled on a clean Windows profile during preparation; installation, file associations, upgrade and uninstall should be verified before distribution. Generative image creation and structural editing have not been thoroughly tested. Not every optional component download and inference path was exercised end to end.
