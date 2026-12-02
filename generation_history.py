"""Small, local history storage for successful image generations.

The module has no UI or model-runtime imports. It stores metadata beside each
generated PNG so the generation history can be read without loading the app.
"""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image
from app_paths import cache_dir


ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parents[2]
DEFAULT_FOLDER = cache_dir() / "generated"
SCHEMA_VERSION = 1
REPLACE_ATTEMPTS = 8
REPLACE_INITIAL_DELAY = 0.05
REPLACE_MAX_DELAY = 0.4


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _json_value(value: Any) -> Any:
    """Convert path-like settings recursively while rejecting opaque objects."""
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"Generation settings contain a non-JSON value: {type(value).__name__}")


def _replace_with_retry(source: Path, destination: Path) -> None:
    delay = REPLACE_INITIAL_DELAY
    for attempt in range(REPLACE_ATTEMPTS):
        try:
            os.replace(source, destination)
            return
        except PermissionError:
            if attempt + 1 >= REPLACE_ATTEMPTS:
                raise
            time.sleep(delay)
            delay = min(REPLACE_MAX_DELAY, delay * 2)


def _temporary_path(destination: Path, suffix: str) -> Path:
    return destination.with_name(
        f"{destination.stem}.{os.getpid()}.{threading.get_ident()}.{uuid.uuid4().hex}.tmp{suffix}"
    )


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = _temporary_path(path, ".json")
    try:
        temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        _replace_with_retry(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def _atomic_png(image: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = _temporary_path(path, ".png")
    try:
        image.save(temp, format="PNG")
        _replace_with_retry(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def record_generation(output: str | Path, settings: dict[str, Any], source: Image.Image | None = None) -> dict[str, Any]:
    """Record one successful output and, when supplied, an untouched RGBA reference copy.

    Creates ``<stem>.history.json`` and optionally ``<stem>.reference.png`` beside
    the output. The legacy ``<stem>.json`` settings sidecar is not modified.
    Returns the newly written history entry.
    """
    result = Path(output).expanduser().resolve()
    if not result.is_file() or result.suffix.lower() != ".png":
        raise ValueError("A successful PNG output file is required")
    if not isinstance(settings, dict) or not settings:
        raise TypeError("settings must be a non-empty dictionary")

    stored_settings = _json_value(settings)
    reference_path: Path | None = None
    if source is not None:
        if not isinstance(source, Image.Image):
            raise TypeError("source must be a PIL.Image.Image or None")
        reference_path = result.with_name(result.stem + ".reference.png")
        # convert() returns a new image and does not alter the caller's source.
        reference = source.copy().convert("RGBA")
        try:
            _atomic_png(reference, reference_path)
        finally:
            reference.close()

    entry = {
        "schema_version": SCHEMA_VERSION,
        "id": uuid.uuid4().hex,
        "created_at": _utc_now(),
        "result_path": str(result),
        "reference_path": str(reference_path.resolve()) if reference_path else None,
        "settings": stored_settings,
    }
    _atomic_json(result.with_name(result.stem + ".history.json"), entry)
    return entry


def _load_entry(result: Path) -> dict[str, Any] | None:
    """Read a history or legacy sidecar, isolating malformed entries."""
    try:
        with Image.open(result) as image:
            image.verify()
    except (OSError, ValueError, TypeError):
        return None

    history_path = result.with_name(result.stem + ".history.json")
    legacy_path = result.with_suffix(".json")
    if history_path.is_file():
        sidecar = history_path
        is_legacy = False
    elif legacy_path.is_file():
        sidecar = legacy_path
        is_legacy = True
    else:
        return None

    try:
        data = json.loads(sidecar.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError, TypeError):
        return None
    if not isinstance(data, dict) or not data:
        return None

    if is_legacy:
        # Older generator versions stored only the settings dictionary.
        if not all(isinstance(key, str) for key in data) or not isinstance(data, dict):
            return None
        try:
            created = datetime.fromtimestamp(result.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")
        except OSError:
            return None
        return {
            "schema_version": None,
            "id": f"legacy:{result.stem}",
            "created_at": created,
            "result_path": str(result.resolve()),
            "reference_path": None,
            "has_reference": False,
            "missing_reference": False,
            "settings": data,
            "legacy": True,
        }

    required = ("schema_version", "id", "created_at", "result_path", "reference_path", "settings")
    if any(key not in data for key in required):
        return None
    if data.get("schema_version") != SCHEMA_VERSION:
        return None
    if not isinstance(data.get("id"), str) or not data["id"].strip():
        return None
    if not isinstance(data.get("created_at"), str) or not data["created_at"].strip():
        return None
    try:
        datetime.fromisoformat(data["created_at"].replace("Z", "+00:00"))
    except ValueError:
        return None
    if not isinstance(data.get("settings"), dict) or not data["settings"]:
        return None
    if not isinstance(data.get("result_path"), str) or not Path(data["result_path"]).is_absolute():
        return None
    try:
        declared_result = Path(data["result_path"]).expanduser().resolve()
        actual_result = result.resolve()
    except (OSError, TypeError, ValueError):
        return None
    if declared_result != actual_result:
        return None

    declared_ref = data.get("reference_path")
    reference_path: str | None = None
    missing_reference = False
    if declared_ref is not None:
        if not isinstance(declared_ref, str) or not declared_ref.strip():
            return None
        try:
            if not Path(declared_ref).is_absolute():
                missing_reference = True
                candidate = None
            else:
                candidate = Path(declared_ref).expanduser().resolve()
            expected = result.with_name(result.stem + ".reference.png").resolve()
            if candidate is not None and candidate == expected and candidate.is_file():
                reference_path = str(candidate)
            else:
                missing_reference = True
        except (OSError, TypeError, ValueError):
            missing_reference = True

    return {
        "schema_version": SCHEMA_VERSION,
        "id": data["id"],
        "created_at": data["created_at"],
        "result_path": str(actual_result),
        "reference_path": reference_path,
        "has_reference": reference_path is not None,
        "missing_reference": missing_reference,
        "settings": data["settings"],
        "legacy": False,
    }


def list_entries(folder: str | Path | None = None) -> list[dict[str, Any]]:
    """List generated PNGs that have a valid new or legacy sidecar.

    Malformed sidecars are skipped without preventing other history entries from
    loading. Reference images are never considered result images, and a reference
    is returned only when its metadata explicitly names the expected sibling file.
    """
    directory = Path(folder).expanduser().resolve() if folder is not None else DEFAULT_FOLDER
    try:
        candidates = sorted(
            (path for path in directory.iterdir()
             if path.is_file() and path.suffix.lower() == ".png"
             and not path.name.lower().endswith(".reference.png")),
            key=lambda path: path.name.casefold(),
        )
    except OSError:
        return []

    entries: list[dict[str, Any]] = []
    seen: set[str] = set()
    for result in candidates:
        entry = _load_entry(result)
        if entry is None:
            continue
        identity = entry["result_path"].casefold()
        if identity in seen:
            continue
        seen.add(identity)
        entries.append(entry)
    entries.sort(key=lambda item: (item["created_at"], item["result_path"].casefold()), reverse=True)
    return entries


def _self_test() -> int:
    """Temporary-directory checks for recording, listing, and legacy recovery."""
    import tempfile

    with tempfile.TemporaryDirectory(prefix="generation-history-", dir=WORKSPACE / "work") as temporary:
        folder = Path(temporary)
        output = folder / "result.png"
        Image.new("RGB", (32, 32), (10, 20, 30)).save(output)
        legacy_settings_path = folder / "result.json"
        legacy_bytes = json.dumps({"old": "settings"}).encode("utf-8")
        legacy_settings_path.write_bytes(legacy_bytes)
        source = Image.new("RGB", (24, 18), (120, 50, 10))
        before_mode, before_size, before_pixel = source.mode, source.size, source.getpixel((0, 0))
        entry = record_generation(output, {"profile": "fixture", "path": Path("model.gguf")}, source)
        assert entry["reference_path"] == str((folder / "result.reference.png").resolve())
        assert source.mode == before_mode and source.size == before_size and source.getpixel((0, 0)) == before_pixel
        assert legacy_settings_path.read_bytes() == legacy_bytes
        with Image.open(entry["reference_path"]) as reference:
            assert reference.mode == "RGBA" and reference.size == before_size
            assert reference.getpixel((0, 0)) == (120, 50, 10, 255)
        assert json.loads((folder / "result.history.json").read_text(encoding="utf-8"))["settings"]["path"] == "model.gguf"

        # One new sidecar wins over the old sidecar for the same output.
        legacy = folder / "legacy.png"
        Image.new("RGB", (16, 16), "blue").save(legacy)
        (folder / "legacy.json").write_text(json.dumps({"prompt": "legacy prompt"}), encoding="utf-8")
        malformed = folder / "malformed.png"
        Image.new("RGB", (8, 8), "red").save(malformed)
        (folder / "malformed.history.json").write_text("{bad json", encoding="utf-8")
        empty = folder / "empty.png"
        Image.new("RGB", (8, 8), "black").save(empty)
        (folder / "empty.history.json").write_text("{}", encoding="utf-8")
        duplicate_ref = folder / "result.reference.png"
        entries = list_entries(folder)
        assert [x["result_path"] for x in entries].count(str(output.resolve())) == 1
        assert not any(x["result_path"] in {str(malformed.resolve()), str(empty.resolve())} for x in entries)
        old_entry = next(x for x in entries if x["result_path"] == str(legacy.resolve()))
        assert old_entry["legacy"] is True and old_entry["reference_path"] is None
        assert len(entries) == 2

        # An explicitly recorded but missing reference is reported as missing and
        # is never guessed from another PNG in the directory.
        reference_sidecar = folder / "legacy.history.json"
        reference_sidecar.write_text(json.dumps({
            "schema_version": 1, "id": "missing-ref", "created_at": _utc_now(),
            "result_path": str(legacy.resolve()), "reference_path": str(folder / "wrong.png"),
            "settings": {"prompt": "legacy prompt"},
        }), encoding="utf-8")
        revised = next(x for x in list_entries(folder) if x["result_path"] == str(legacy.resolve()))
        assert revised["reference_path"] is None and revised["missing_reference"] is True
        assert duplicate_ref.is_file()
    print("generation_history self-test passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(_self_test())
