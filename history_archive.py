"""Serialize the editable History panel into a native project archive."""
from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path
import zipfile

from PIL import Image


HISTORY_MEMBER = "history/history.json"


class HistoryMemoryError(ValueError):
    pass


def write_edit_history(archive, document, payload):
    if not payload:
        return

    image_names = {}
    next_image = 0

    def add_image(image):
        nonlocal next_image
        if image is None:
            return None
        key = id(image)
        if key in image_names:
            return image_names[key]
        name = f"history/images/{next_image}.png"
        next_image += 1
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        archive.writestr(name, buffer.getvalue())
        image_names[key] = name
        return name

    # The current checkpoint already has an image entry in project.json.
    for index, layer in enumerate(document.layers):
        image_names[id(layer.pixels)] = f"layers/{index}.png"
    if document.selection is not None:
        image_names[id(document.selection)] = "selection.png"
    for index, mask in enumerate(getattr(document, "selection_maps", {}).values()):
        image_names[id(mask)] = f"layer_selections/{index}.png"

    def encode(value):
        if isinstance(value, Image.Image):
            return {"$image": add_image(value)}
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, Path):
            return {"$path": str(value)}
        if isinstance(value, dict):
            return {"$dict": [[encode(key), encode(item)] for key, item in value.items()]}
        if isinstance(value, tuple):
            return {"$tuple": [encode(item) for item in value]}
        if isinstance(value, list):
            return {"$list": [encode(item) for item in value]}
        if isinstance(value, set):
            return {"$set": [encode(item) for item in value]}
        try:
            import numpy as np
            if isinstance(value, np.ndarray):
                return {"$array": value.tolist(), "dtype": str(value.dtype), "shape": list(value.shape)}
        except ImportError:
            pass
        raise TypeError(f"Unsupported history value: {type(value).__name__}")

    def encode_layer(layer):
        return {"name": layer.name, "pixels": add_image(layer.pixels),
                "x": layer.x, "y": layer.y, "visible": layer.visible,
                "identity": layer.identity, "opacity": layer.opacity,
                "blend_mode": getattr(layer, "blend_mode", "normal"),
                "lock_pixels": bool(getattr(layer, "lock_pixels", False)),
                "lock_alpha": bool(getattr(layer, "lock_alpha", False)),
                "lock_position": bool(getattr(layer, "lock_position", False)),
                "group_id": str(getattr(layer, "group_id", "")),
                "group_name": str(getattr(layer, "group_name", "")),
                "group_visible": bool(getattr(layer, "group_visible", True)),
                "clipped_to_below": bool(getattr(layer, "clipped_to_below", False)),
                "effects": getattr(layer, "effects", {})}

    def encode_document_state(state):
        layers, active, selection, size, overflow = state
        return {"layers": None if layers is None else [encode_layer(layer) for layer in layers],
                "active": active, "selection": add_image(selection), "size": list(size),
                "overflow": encode(overflow)}

    def encode_saved(saved):
        document_ref, revision, state, undo_history, fields = saved
        encoded_fields = {}
        for name, value in fields.items():
            try:
                encoded_fields[name] = encode(value)
            except TypeError:
                # Transient UI/cache values are not needed to restore a project state.
                continue
        return {"source_document": id(document_ref), "revision": revision,
                "state": encode_document_state(state),
                "undo_history": [encode_document_state(item) for item in undo_history],
                "fields": encoded_fields}

    states = [{"label": label, "saved": encode_saved(saved)}
              for _, label, saved in payload.get("states", ())]
    snapshots = [{"name": name, "saved": encode_saved(saved)}
                 for name, saved in payload.get("snapshots", ())]
    manifest = {"version": 1, "index": payload.get("index", -1),
                "states": states, "snapshots": snapshots}
    archive.writestr(HISTORY_MEMBER, json.dumps(manifest, ensure_ascii=False, separators=(",", ":")))


def read_edit_history(path, document=None):
    with zipfile.ZipFile(path) as archive:
        if HISTORY_MEMBER not in archive.namelist():
            return None
        manifest = json.loads(archive.read(HISTORY_MEMBER))
        if manifest.get("version") != 1:
            raise ValueError("Versione della cronologia del progetto non supportata.")

        image_names = set()

        def find_images(value):
            if isinstance(value, dict):
                if isinstance(value.get("$image"), str):
                    image_names.add(value["$image"])
                for child in value.values():
                    find_images(child)
            elif isinstance(value, list):
                for child in value:
                    find_images(child)

        find_images(manifest)
        for name in image_names:
            if not name.startswith(("history/images/", "layers/", "selection.png", "layer_selections/")):
                raise ValueError("Percorso immagine non valido nella cronologia.")
            if name not in archive.namelist():
                raise ValueError("Immagine mancante nella cronologia del progetto.")

        # Keep project opening safe when restoring the optional history would
        # exceed available RAM; the history data remains intact in the archive.
        try:
            from project_memory import available_memory
            free = available_memory()
            required = 0
            if free is not None:
                for name in image_names:
                    if not name.startswith("history/images/"):
                        continue
                    with archive.open(name) as stream, Image.open(stream) as image:
                        required += image.width * image.height * 4
                if required > free * 0.65:
                    raise HistoryMemoryError("Memoria libera insufficiente per caricare la cronologia del progetto. Il documento è stato aperto; la cronologia resta salvata nel file.")
        except HistoryMemoryError:
            raise

        images = {}

        def image(name):
            if name is None:
                return None
            if name not in images:
                if document is not None and name.startswith("layers/"):
                    try:images[name] = document.layers[int(Path(name).stem)].pixels
                    except (IndexError, ValueError):pass
                if document is not None and name == "selection.png":
                    images[name] = document.selection
                if document is not None and name.startswith("layer_selections/"):
                    try:images[name] = list(document.selection_maps.values())[int(Path(name).stem)]
                    except (IndexError, ValueError):pass
                if name not in images:
                    with archive.open(name) as stream, Image.open(stream) as opened:
                        images[name] = opened.copy()
            return images[name]

        def decode(value):
            if isinstance(value, dict):
                if "$image" in value:
                    return image(value["$image"])
                if "$path" in value:
                    return Path(value["$path"])
                if "$dict" in value:
                    return {decode(key): decode(item) for key, item in value["$dict"]}
                if "$tuple" in value:
                    return tuple(decode(item) for item in value["$tuple"])
                if "$list" in value:
                    return [decode(item) for item in value["$list"]]
                if "$set" in value:
                    return set(decode(item) for item in value["$set"])
                if "$array" in value:
                    import numpy as np
                    return np.asarray(value["$array"], dtype=value["dtype"]).reshape(value["shape"])
            return value

        def decode_layer(item):
            from editor import Layer
            return Layer(str(item["name"]), image(item["pixels"]), int(item["x"]), int(item["y"]),
                         bool(item["visible"]), str(item["identity"]),
                         max(0, min(100, int(item.get("opacity", 100)))),
                         blend_mode=str(item.get("blend_mode", "normal")),
                         lock_pixels=bool(item.get("lock_pixels", False)),
                         lock_alpha=bool(item.get("lock_alpha", False)),
                         lock_position=bool(item.get("lock_position", False)),
                         group_id=str(item.get("group_id", "")),
                         group_name=str(item.get("group_name", "")),
                         group_visible=bool(item.get("group_visible", True)),
                         clipped_to_below=bool(item.get("clipped_to_below", False)),
                         effects=item.get("effects", {}))

        def decode_document_state(item):
            layers = None if item["layers"] is None else [decode_layer(layer) for layer in item["layers"]]
            return (layers, int(item["active"]), image(item["selection"]), tuple(item["size"]),
                    decode(item["overflow"]))

        def decode_saved(item):
            fields = {}
            for name, value in item.get("fields", {}).items():
                try:
                    fields[name] = decode(value)
                except (KeyError, TypeError, ValueError):
                    continue
            return {"source_document": int(item.get("source_document", 0)),
                    "revision": int(item.get("revision", 0)),
                    "state": decode_document_state(item["state"]),
                    "undo_history": [decode_document_state(value) for value in item.get("undo_history", ())],
                    "fields": fields}

        return {"index": int(manifest.get("index", -1)),
                "states": [{"label": item.get("label", "Modifica"), "saved": decode_saved(item["saved"])}
                           for item in manifest.get("states", ())],
                "snapshots": [{"name": item.get("name", "Snapshot"), "saved": decode_saved(item["saved"])}
                              for item in manifest.get("snapshots", ())]}
