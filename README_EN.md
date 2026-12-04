# AutomAzioneHC

[Italiano](README.md) · [English](README_EN.md)

AutomAzioneHC makes image cutouts easier and aims for high accuracy through configurable automation. Subject recognition is followed by selection and refinement steps that you can inspect and correct manually.

The editor also includes a polygonal lasso, magic wand, brushes, eraser, layers, video frames and local AI upscaling. Generative and guided image editing features are optional.

**Version:** 0.1.13 · **System:** Windows 10/11, 64-bit · **License:** GPL-3.0-or-later.

See [CHANGELOG_EN.md](CHANGELOG_EN.md) for this release's changes. The Italian changelog is [CHANGELOG.md](CHANGELOG.md).

## Installation

Download `AutomAzioneHC-Setup-0.1.13.exe` from the [Releases page](https://github.com/xandreaxbelliax-commits/AutomAzioneHC/releases) and run the installer. You can choose the destination folder, whether to create a Desktop shortcut, and whether to launch the app after installation. Windows may ask permission to install the Microsoft Visual C++ runtime if it is missing or outdated.

New projects use the `.aahc` extension. Existing `.scontorno` projects remain supported. Setup registers the project format for the current Windows user and does not silently make AutomAzioneHC the default app.

## AI and optional components

Install external components explicitly from **External Components → Manage External Components…**. You can review each source and license, install or remove components. AI models and engines are not included with the installer and are not downloaded at startup.

Generative AI features have not yet been thoroughly tested and may have issues. The app shows this notice in the generation and structural-edit windows. Model terms are separate from the app's license and may restrict some uses. Sources and licenses are listed in the [English component inventory](THIRD_PARTY_COMPONENTS_EN.md) and [English license notices](THIRD_PARTY_NOTICES_EN.md). The Italian files remain available: [inventario](THIRD_PARTY_COMPONENTS.md) · [avvisi](THIRD_PARTY_NOTICES.md).

## Guides and shortcuts

Open **Help → Tool Instructions** or **Help → Shortcuts**. The command palette opens with **Ctrl+Shift+P**. Read the [English user guide](GUIDE_EN.md) or the [Italian user guide](GUIDA.md).

## Support the project

The purple **☕ Donate** button in the action bar opens a window with a QR code and clickable PayPal link. Contributions are optional and do not unlock features. You can also donate directly via [PayPal](https://paypal.me/6Sh6in6). See [Support the project](SOSTIENI_EN.md) or [Sostieni il progetto](SOSTIENI.md) for details. To support authors of external components, use the official links listed in the third-party inventory.

## Developer setup

Use Python 3.12 64-bit with Tcl/Tk 8.6. Prepare the local environment with:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\packaging\prepare-environment.ps1
```

Then run `AutomAzioneHC.cmd`. Windows build instructions and verification status are in [English](INSTALLER-REQUIREMENTS_EN.md) and [Italian](INSTALLER-REQUIREMENTS.md).

## License

AutomAzioneHC's original code and documentation are distributed under the **GNU GPL version 3 or later** (`GPL-3.0-or-later`); the license text is in [LICENSE](LICENSE). Dependencies, models and other external content retain their own terms, listed in [THIRD_PARTY_COMPONENTS_EN.md](THIRD_PARTY_COMPONENTS_EN.md) and [THIRD_PARTY_NOTICES_EN.md](THIRD_PARTY_NOTICES_EN.md). Images and projects created by users do not become GPL-licensed merely because they are edited with this program.
