# AutomAzioneHC

[English](VARIANT_EN.md) · [Italiano](VARIANTE.md)

This repository contains the distributable AutomAzioneHC variant. Its application code and project files are maintained separately from the author's other products.

New projects are saved as .aahc files; existing .scontorno files remain openable. Settings, presets, models and caches are stored in the user's data directory ( %LOCALAPPDATA%/AutomAzioneHC on Windows). The AUTOMAZIONEHC_DATA_DIR and AUTOMAZIONEHC_MODELS_DIR variables can change these locations.

The **External Components → Manage External Components…** manager installs and removes AI models, video tools and other optional components on request. Models and engines are not included in the app or installer. Their licenses and attributions are listed in THIRD_PARTY_COMPONENTS_EN.md and THIRD_PARTY_NOTICES_EN.md.

Prepare the development environment with packaging/prepare-environment.ps1 and build the Windows setup with packaging/build-release.ps1. The build uses 64-bit Python 3.12 with Tcl/Tk 8.6. Public release 0.1.18 status and verification limits are documented in INSTALLER-REQUIREMENTS_EN.md and CHANGELOG_EN.md.
