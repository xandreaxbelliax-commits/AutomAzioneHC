"""Per-user storage paths for AutomAzioneHC."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
from typing import Mapping


APP_FOLDER = "AutomAzioneHC-Next"
DATA_DIR_ENV = "AUTOMAZIONEHC_DATA_DIR"
MODELS_DIR_ENV = "AUTOMAZIONEHC_MODELS_DIR"


def app_data_dir(environ: Mapping[str, str] | None = None) -> Path:
    """Return the writable per-user data root without creating it."""
    env = os.environ if environ is None else environ
    override = env.get(DATA_DIR_ENV)
    if override:
        return Path(override).expanduser()

    local = env.get("LOCALAPPDATA")
    if local:
        return Path(local).expanduser() / APP_FOLDER

    xdg = env.get("XDG_DATA_HOME")
    if xdg:
        return Path(xdg).expanduser() / APP_FOLDER

    if os.name == "nt":
        return Path.home() / "AppData" / "Local" / APP_FOLDER
    return Path.home() / ".local" / "share" / APP_FOLDER


def config_dir(environ: Mapping[str, str] | None = None) -> Path:
    return app_data_dir(environ) / "config"


def model_dir(environ: Mapping[str, str] | None = None) -> Path:
    env = os.environ if environ is None else environ
    override = env.get(MODELS_DIR_ENV)
    if override:
        return Path(override).expanduser()
    return app_data_dir(env) / "models"


def cache_dir(environ: Mapping[str, str] | None = None) -> Path:
    return app_data_dir(environ) / "cache"


def user_config_path(
    name: str,
    *,
    legacy_path: str | Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> Path:
    """Return a writable config path, copying an old local file once if needed.

    The legacy file is intentionally retained as a recovery copy. Existing
    user data always wins over a legacy copy on later launches.
    """
    if not name or Path(name).name != name or "/" in name or "\\" in name:
        raise ValueError("Il nome file di configurazione non è valido.")

    destination = config_dir(environ) / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not destination.exists() and legacy_path is not None:
        legacy = Path(legacy_path)
        if legacy.is_file():
            temporary = destination.with_name(destination.name + ".migrating")
            try:
                shutil.copy2(legacy, temporary)
                temporary.replace(destination)
            finally:
                temporary.unlink(missing_ok=True)
    return destination
