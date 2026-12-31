# AutomAzioneHC Next

**Current preview:** 0.1.0-next.8 · [Windows installer and SHA-256](https://github.com/xandreaxbelliax-commits/AutomAzioneHC/releases/tag/v0.1.0-next.8)

Experimental Rust editor with Python runtime components for AI, video and automation. This directory is independent of the stable application.

## Windows setup

1. Install Rust with the MSVC toolchain and Visual Studio Build Tools with **Desktop development with C++**.
2. Install Python 3.12. In this directory, create a virtual environment with `py -3.12 -m venv .venv`.
3. Install the runtime dependencies with `.venv\Scripts\python.exe -m pip install -r requirements.txt`.
4. For additional AI and content-aware features, install `requirements-optional.txt`. Torch may require a CPU- or GPU-specific distribution.
5. Run `Compila-Next.cmd`, then `Avvia-Next.cmd`.

The first build downloads Rust dependencies. AI models are installed separately through External Components and are not included here. Set `AUTOMAZIONEHC_PYTHON` to use a different Python interpreter.

Next stores its application data separately in the user’s `AutomAzioneHC-Next` folder. To reuse an existing model directory, set `AUTOMAZIONEHC_MODELS_DIR` explicitly.

## Contents

- `rust_ui_prototype/` contains the Rust source and UI resources.
- `runtime/` contains the Python process bridge.
- Root `.py` files provide the Python runtime modules.
- `assets/` contains shared graphics.
- `licenses/` and the license files beside the fonts document bundled components.

Executables are built in `target/release/`. Build outputs, downloaded models, virtual environments, benchmarks and test result files are excluded.

## Avvio in italiano

Su Windows installa Rust MSVC, Visual Studio Build Tools per C++ e Python 3.12. Crea `.venv` e installa `requirements.txt` come indicato sopra. Esegui `Compila-Next.cmd` e poi `Avvia-Next.cmd`. I modelli IA si installano separatamente.

## Windows installer

The current installer version is in `VERSION.txt`. The installer places Next in a separate per-user directory and keeps the stable installation and user data intact. Microsoft Visual C++ x64 may require an administrator prompt if its runtime is missing or outdated.

Maintainers can build the installer with `packaging/Build-Installer-Next.ps1`. Supply the paths to Python 3.12, its installed runtime dependencies, the extra dependency directory, NSIS 3, a Microsoft-signed VC++ x64 redistributable, and a new build directory. Run from a Visual Studio C++ developer environment with Cargo available. The installer is written to `dist/`, which is excluded from Git. Publish the executable as a GitHub Release asset.

## Installer in italiano

L'installer installa Next nella cartella utente separata. Se manca il runtime Microsoft Visual C++ x64 può chiedere i permessi di amministratore. Il file di installazione si trova in `dist/` e va allegato alla release GitHub.
