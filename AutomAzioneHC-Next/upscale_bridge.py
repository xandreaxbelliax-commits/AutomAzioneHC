"""Validated file-based adapter from the Rust UI worker to the Python upscaler."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from PIL import Image


class UpscaleBridgeCancelled(Exception):
    pass


def run_upscale_request(
    request: dict,
    cancel_event,
    report: Callable[[int, str], None],
    *,
    upscale_fn=None,
    progress_parser=None,
) -> list[dict]:
    """Upscale RGBA layer files and atomically publish complete PNG outputs.

    The injectable engine/parser keep protocol and file handling testable without
    downloading weights or loading a neural network.
    """
    if not isinstance(request, dict):
        raise ValueError("La richiesta di ingrandimento non è valida.")
    model = request.get("model")
    factor = request.get("factor")
    tile = request.get("tile")
    device = request.get("device")
    jobs = request.get("jobs")
    if not isinstance(model, str) or not model.strip():
        raise ValueError("Scegli un modello di ingrandimento.")
    if type(factor) is not int or factor not in (2, 3, 4):
        raise ValueError("Il fattore deve essere 2×, 3× o 4×.")
    if type(tile) is not int or tile not in (64, 96, 128, 256):
        raise ValueError("La dimensione delle porzioni non è valida.")
    if device not in ("Auto", "Processore", "GPU NVIDIA"):
        raise ValueError("Il dispositivo di calcolo non è valido.")
    if not isinstance(jobs, list) or not jobs or len(jobs) > 512:
        raise ValueError("La richiesta deve contenere da 1 a 512 livelli.")

    if upscale_fn is None or progress_parser is None:
        from upscale import parse_progress_percent, upscale

        upscale_fn = upscale_fn or upscale
        progress_parser = progress_parser or parse_progress_percent

    normalized = []
    total_weight = 0
    destinations = set()
    for entry in jobs:
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("input"), str)
            or not isinstance(entry.get("output"), str)
        ):
            raise ValueError("Percorso di un livello non valido nella richiesta.")
        source = Path(entry["input"])
        destination = Path(entry["output"])
        if not source.is_file():
            raise FileNotFoundError(f"Immagine di livello non trovata: {source}")
        if source.resolve() == destination.resolve():
            raise ValueError("L’output non può sovrascrivere l’immagine sorgente.")
        destination_key = destination.resolve()
        if destination_key in destinations:
            raise ValueError("La richiesta contiene percorsi di output duplicati.")
        if destination.exists():
            raise FileExistsError(f"Il file di output esiste già: {destination}")
        destinations.add(destination_key)
        with Image.open(source) as image:
            size = image.size
        if size[0] < 1 or size[1] < 1:
            raise ValueError("Un livello non contiene pixel validi.")
        weight = size[0] * size[1]
        total_weight += weight
        normalized.append((source, destination, size, weight))

    completed_weight = 0
    previous_percent = 0
    outputs = []
    temporary_paths = []
    try:
        for position, (source, destination, size, weight) in enumerate(normalized, 1):
            if cancel_event.is_set():
                raise UpscaleBridgeCancelled("Ingrandimento annullato.")
            label = f"Livello {position}/{len(normalized)}"
            last_local = 0.0

            def on_progress(text):
                nonlocal last_local, previous_percent
                measured = progress_parser(text)
                if measured is not None:
                    last_local = max(last_local, min(100.0, float(measured)))
                overall = int((completed_weight + weight * last_local / 100.0) * 100 / total_weight)
                previous_percent = max(previous_percent, min(99, overall))
                report(previous_percent, f"{label} • {text}" if text else label)

            with Image.open(source) as image:
                rgba = image.convert("RGBA")
            try:
                result = upscale_fn(
                    rgba,
                    model,
                    factor,
                    cancel_event,
                    on_progress,
                    tile=tile,
                    device=device,
                )
            except Exception as error:
                if cancel_event.is_set():
                    raise UpscaleBridgeCancelled("Ingrandimento annullato.") from error
                raise
            if cancel_event.is_set():
                raise UpscaleBridgeCancelled("Ingrandimento annullato.")
            expected_size = (size[0] * factor, size[1] * factor)
            if result.size != expected_size:
                raise ValueError(
                    f"Il modello ha restituito {result.width} × {result.height} px, "
                    f"ma erano attesi {expected_size[0]} × {expected_size[1]} px."
                )

            destination.parent.mkdir(parents=True, exist_ok=True)
            temporary = destination.with_name(destination.name + ".partial.png")
            temporary_paths.append(temporary)
            result.save(temporary, format="PNG")
            temporary.replace(destination)
            outputs.append({"path": str(destination), "width": result.width, "height": result.height})
            completed_weight += weight
            previous_percent = max(previous_percent, min(99, int(completed_weight * 100 / total_weight)))
            report(previous_percent, f"{label} • completato")

        return outputs
    except Exception:
        for path in temporary_paths:
            path.unlink(missing_ok=True)
        for output in outputs:
            Path(output["path"]).unlink(missing_ok=True)
        raise
