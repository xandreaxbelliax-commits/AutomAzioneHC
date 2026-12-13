# Windows installer and verification status

[Italiano](INSTALLER-REQUIREMENTS.md) · [English](INSTALLER-REQUIREMENTS_EN.md)

## Public release 0.1.18

- The public release is [v0.1.18 on GitHub](https://github.com/xandreaxbelliax-commits/AutomAzioneHC/releases/tag/v0.1.18).
- Windows x64 installer: **AutomAzioneHC-Setup-0.1.18.exe** · published size: 315,946,137 bytes · SHA-256: **D9C0EC3362298A6245931A7C83C44C52F04AA66A20EE86DB27980081B50C85FC**.
- The release notes report 526 automated tests passing. This does not mean every optional model or generative workflow was tested end to end.
- The installer includes the app and license notices, but not AI models or optional engines; the app downloads them only after an explicit request.

## Installing the application

- Supported system: Windows 10 or 11, 64-bit.
- Setup offers all 11 languages. The main installation and uninstall screens are also translated into Bengali and Urdu; uncommon NSIS prompts and error details may still appear in English.
- Setup offers a destination folder and asks whether to create a Desktop shortcut and launch the app when installation finishes.
- The optional donation page appears before the GPL-3.0-or-later license.
- If the required Microsoft Visual C++ runtime is missing or outdated, Windows may ask permission to install it. Uninstalling AutomAzioneHC does not remove this shared runtime.
- The .aahc file association is registered for the current user; setup does not silently change the Windows default app. Existing .scontorno projects remain supported.
- User projects and personal data are not included in the installer. Uninstall removes application files and preserves user projects.

## Build requirements

- Windows x64, CPython 3.12 x64 with Tcl/Tk 8.6.
- Runtime and build dependencies are pinned in requirements-lock.txt, requirements-torch-cpu-lock.txt and the packaging/ configuration.
- NSIS 3.13 is needed only to build setup; end users do not need NSIS.
- Prepare the environment with packaging/prepare-environment.ps1, then run packaging/build-release.ps1.
- **Codex on Windows:** run build-release.ps1 outside the sandbox. Inside the sandbox, makensis.exe may stop with “Invalid system DLL relocation”; outside it, makensis /VERSION starts normally. Do not download NSIS again.
- The build checks that AI models, user data and the unused OpenCV LGPL FFmpeg plugin are not bundled.

## Verification and limits

- The public v0.1.18 release notes report 526 automated tests passing and publish the installer listed above.
- Generative image creation and structural editing have not been thoroughly tested; the app shows a warning in those windows.
- Not every optional component download and inference path was tested end to end with this installer. Check sources and licenses in THIRD_PARTY_COMPONENTS_EN.md before using them.
