# AutomAzioneHC

[English](README.md) · [Italiano](README_IT.md)

AutomAzioneHC makes image cutouts easier and aims for highly accurate results through configurable automation: subject recognition is followed by selection and refinement steps that you can review and correct manually.

It also includes image editing tools such as the polygonal lasso, magic wand, brushes and eraser, plus layers, video frames and animation. Local AI can upscale images; generative and guided editing features are optional.

**Version:** 0.1.18 · **System:** Windows 10/11, 64-bit · **License:** GPL-3.0-or-later.

See [CHANGELOG_EN.md](CHANGELOG_EN.md) for changes in this version. The Italian changelog is available in [CHANGELOG.md](CHANGELOG.md).

## AutomAzioneHC Next — experimental preview

The separate Rust/Python edition is in [AutomAzioneHC-Next](AutomAzioneHC-Next/README.md). Download the [Next 0.1.0-next.8 installer](https://github.com/xandreaxbelliax-commits/AutomAzioneHC/releases/tag/v0.1.0-next.8) from its prerelease. It installs alongside the stable edition. The release includes the installer and SHA-256 checksum.

## Installation

Download the Windows x64 installer from the [**Releases** page](https://github.com/xandreaxbelliax-commits/AutomAzioneHC/releases). Setup lets you choose the destination folder, create a Desktop shortcut and launch the app when installation finishes.

Setup offers all 11 languages. You can also change the app language later from the **Language** menu; your choice is saved for your Windows user account.

New projects use the `.aahc` extension. Existing `.scontorno` projects created with Scontorno Studio remain supported. Installation registers the project format for the current Windows user and does not silently make AutomAzioneHC the default app.

## AI and optional components

Install external components explicitly from **External Components → Manage External Components…**. You can review each source and license, install components, or remove them. Models and engines are not bundled with the installer and are not downloaded at startup.

Generative AI features have not yet been thoroughly tested and may have issues. The app shows this notice in the generation and structural-edit windows. Model terms are separate from the app's license and may restrict some uses; review the [component and attribution inventory](THIRD_PARTY_COMPONENTS_EN.md) before installation.

## Guides and shortcuts

Open **Help → Tool Instructions** or **Help → Shortcuts**. The command palette opens with **Ctrl+Shift+P**. See the [English user guide](GUIDE_EN.md) and [Italian user guide](GUIDA.md).

The translation source map and checklist for adding languages are in [LOCALIZATION.md](LOCALIZATION.md).

## Support the project

The purple **☕ Donate** button in the action bar opens a large window with a QR code and clickable PayPal link. Contributions are optional and do not unlock features. You can also donate directly via [PayPal](https://paypal.me/6Sh6in6). Read [Support the project](SOSTIENI_EN.md) or [Sostieni il progetto](SOSTIENI.md). Use the official links in the [English component inventory](THIRD_PARTY_COMPONENTS_EN.md) to support model and library authors.

## Project and technical notes

Read the [release-variant overview](VARIANT_EN.md), [research on local cutout models](RESEARCH_EN.md), or the [English performance-log overview](PERF_EN.md). The detailed chronological performance log remains available in Italian in [PERF.md](PERF.md).

## Developer setup

Use 64-bit Python 3.12 with Tcl/Tk 8.6. Prepare the environment with:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\packaging\prepare-environment.ps1
```

Then run `AutomAzioneHC.cmd`. Windows build instructions and verification status are in [INSTALLER-REQUIREMENTS_EN.md](INSTALLER-REQUIREMENTS_EN.md) and [INSTALLER-REQUIREMENTS.md](INSTALLER-REQUIREMENTS.md).

## License

The original AutomAzioneHC code and documentation are distributed under the **GNU GPL version 3 or later** (`GPL-3.0-or-later`); see [LICENSE](LICENSE). Dependencies, models and other third-party content retain their own terms, listed in [THIRD_PARTY_COMPONENTS_EN.md](THIRD_PARTY_COMPONENTS_EN.md) and [THIRD_PARTY_NOTICES_EN.md](THIRD_PARTY_NOTICES_EN.md). Images and projects created by users do not become GPL-licensed merely because they are edited with this program.
