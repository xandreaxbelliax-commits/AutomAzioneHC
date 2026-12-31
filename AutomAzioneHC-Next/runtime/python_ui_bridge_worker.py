#!/usr/bin/env python3
"""Persistent Python worker for the isolated Rust UI prototype."""
from __future__ import annotations

import queue
import os
import sys
import threading
import time
from pathlib import Path


# Keep the machine-readable protocol on a private UTF-8 byte stream. Route
# Python and native-library stdout diagnostics to stderr so they cannot corrupt
# newline-delimited protocol messages.
try:
    _protocol_stdout = os.fdopen(os.dup(sys.stdout.fileno()), "wb", buffering=0)
    os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
    sys.stdout = sys.stderr
except (AttributeError, OSError):
    _protocol_stdout = sys.stdout.buffer


def send(message: str) -> None:
    _protocol_stdout.write((message + "\n").encode("utf-8", errors="replace"))


def clean_field(value: object) -> str:
    """Keep user/model text from breaking the tab-delimited protocol."""
    return str(value).replace("\r", " ").replace("\n", " ").replace("\t", " ")


def main() -> int:
    commands: queue.Queue[str | tuple[str, threading.Event]] = queue.Queue()
    active_cancel: list[threading.Event | None] = [None]
    pending_video_cancels: set[threading.Event] = set()
    cancel_lock = threading.Lock()
    repository = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(repository))
    engine = None
    inference_cancelled_error = None
    image_loader = None
    engine_import_error = None
    try:
        # Import NumPy/Pillow before the stdin-reader thread starts. This keeps
        # native module initialization away from a Python thread blocked on a
        # pipe read and makes READY mean the real Engine modules are prepared.
        from engine import Engine, InferenceCancelledError, load_image

        engine = Engine()
        inference_cancelled_error = InferenceCancelledError
        image_loader = load_image
    except Exception as error:
        engine_import_error = f"{type(error).__name__}: {error}"

    # On Windows, importing SciPy's native BLAS modules after the stdin
    # reader has blocked in a native pipe read can deadlock the loader.
    # Keep optional SciPy failures local to features that require it.
    try:
        import scipy.ndimage
    except ImportError:
        pass

    def read_commands() -> None:
        # Rust sends UTF-8 JSON through a pipe.  Do not let the Windows locale
        # code page rewrite model names (for example the long dash in
        # "Real-ESRGAN — anime veloce") before json.loads sees them.
        for raw_line in sys.stdin.buffer:
            try:
                command = raw_line.decode("utf-8").rstrip("\r\n")
            except UnicodeDecodeError as error:
                send(f"RESULT\terror	Protocollo UTF-8 non valido: {error}")
                continue
            if command == "CANCEL":
                with cancel_lock:
                    cancel = active_cancel[0]
                    if cancel is not None:
                        cancel.set()
                    # RUN_VIDEO may be queued while Python is still starting.
                    # Preserve cancellation until its handler starts.
                    for pending in pending_video_cancels:
                        pending.set()
                continue
            if command == "SHUTDOWN":
                with cancel_lock:
                    cancel = active_cancel[0]
                    if cancel is not None:
                        cancel.set()
                    for pending in pending_video_cancels:
                        pending.set()
                commands.put(command)
                return
            if command.startswith("RUN_VIDEO\t") and command.count("\t") == 2:
                cancel = threading.Event()
                with cancel_lock:
                    pending_video_cancels.add(cancel)
                commands.put((command, cancel))
            else:
                commands.put(command)
        with cancel_lock:
            cancel = active_cancel[0]
            if cancel is not None:
                cancel.set()
            for pending in pending_video_cancels:
                pending.set()
        commands.put("SHUTDOWN")

    threading.Thread(target=read_commands, name="ui-bridge-command-reader", daemon=True).start()
    send("READY")

    while True:
        request = commands.get()
        video_request_cancel = None
        if isinstance(request, tuple):
            request, video_request_cancel = request
        fields = request.split("\t", 3)
        command = fields[0]
        if command == "SHUTDOWN":
            send("STOPPED")
            return 0
        if command == "RUN_MOCK":
            mode = fields[1] if len(fields) > 1 else "success"
            cancel = threading.Event()
            with cancel_lock:
                active_cancel[0] = cancel
            step_delay = 1.0 if mode == "long" else 0.06
            try:
                for percent in (5, 25, 50, 75, 100):
                    if cancel.is_set():
                        break
                    send(f"PROGRESS\t{percent}\tTest worker {percent}% — avanzamento")
                    if cancel.wait(step_delay):
                        break
                if cancel.is_set():
                    send("RESULT\tcancelled\tOperazione annullata")
                elif mode == "error":
                    send("RESULT\terror\tErrore di prova richiesto — é")
                else:
                    send("RESULT\tok\tTest worker completato — è")
            finally:
                with cancel_lock:
                    active_cancel[0] = None
            continue

        if command == "RUN_VIDEO" and len(fields) == 3:
            input_path = Path(fields[1])
            cache_root = Path(fields[2])
            cancel = video_request_cancel or threading.Event()
            with cancel_lock:
                pending_video_cancels.discard(cancel)
                active_cancel[0] = cancel
            try:
                if cancel.is_set():
                    send("RESULT\tcancelled\tDecodifica video annullata")
                    continue
                if not input_path.is_file():
                    raise FileNotFoundError(f"Video non trovato: {input_path}")
                from video_tools import extract_video, video_extraction_percent

                def report_video_frames(completed, estimated, complete):
                    percent = video_extraction_percent(completed, estimated, complete=complete)
                    if complete:
                        label = f"Estrazione video completata · {completed} frame"
                    elif estimated:
                        label = f"Estrazione video · {completed} / circa {estimated} frame"
                    else:
                        label = f"Estrazione video · {completed} frame salvati"
                    send(f"PROGRESS\t{percent or 0}\t{clean_field(label)}")

                cache_root.mkdir(parents=True, exist_ok=True)
                send("PROGRESS\t0\tPreparazione della decodifica video")
                info = extract_video(
                    input_path,
                    cache_root,
                    cancel,
                    frame_progress=report_video_frames,
                    # The Rust UI creates its own thumbnails from the decoded pixels.
                    write_thumbnails=False,
                    # Lossless PNG compression favors import speed for the temporary cache.
                    frame_compress_level=1,
                )
                if info.get("cancelled") or cancel.is_set():
                    send(f"RESULT\tcancelled\t{clean_field('Decodifica video annullata')}")
                elif int(info.get("count", 0)) < 1:
                    raise RuntimeError("Il video non contiene fotogrammi leggibili.")
                else:
                    import json

                    payload = json.dumps(info, ensure_ascii=False, separators=(",", ":"))
                    send(f"PROGRESS\t100\tDecodifica video completata")
                    send(f"RESULT\tok\t{payload}")
            except Exception as error:
                send(f"RESULT\terror\t{clean_field(type(error).__name__ + ': ' + str(error))}")
            finally:
                with cancel_lock:
                    active_cancel[0] = None
            continue

        if command == "RUN_IMAGE_BATCH" and len(fields) == 2:
            cancel = threading.Event()
            with cancel_lock:
                active_cancel[0] = cancel
            try:
                import json

                from image_batch import ImageBatchInterrupted, image_batch, image_files

                if engine_import_error is not None or engine is None:
                    raise RuntimeError(
                        f"Engine Python non disponibile: {engine_import_error or 'import non riuscito'}"
                    )
                request = json.loads(fields[1])
                if not isinstance(request, dict):
                    raise ValueError("La richiesta batch immagini deve essere un oggetto JSON.")
                files = request.get("files")
                folder = request.get("folder")
                destination = request.get("destination")
                settings = request.get("settings")
                if files is None and isinstance(folder, str) and folder.strip():
                    files = [
                        str(path)
                        for path in image_files(folder, recursive=bool(request.get("recursive", False)))
                    ]
                    send(f"PROGRESS\t1\tScansione completata: {len(files)} immagini")
                if not isinstance(files, list) or not all(isinstance(path, str) for path in files):
                    raise ValueError("Scegli una cartella valida o fornisci un elenco di file.")
                if not isinstance(destination, str) or not destination.strip():
                    raise ValueError("Cartella di destinazione batch non valida.")
                if settings is None:
                    from automation_presets import default_preset

                    settings = default_preset()
                    settings["control"] = bool(request.get("control", True))
                    settings["independent_selection"] = True
                    settings["export"] = False
                if not isinstance(settings, dict):
                    raise ValueError("Impostazioni automazione batch non valide.")
                if not files:
                    raise ValueError("La cartella non contiene immagini da elaborare.")

                progress_state = {
                    "position": 1,
                    "total": max(1, len(files)),
                    "current": 0,
                }

                def report_dual_progress(current: int, label: str) -> None:
                    position = int(progress_state["position"])
                    total = int(progress_state["total"])
                    current = max(0, min(100, int(current)))
                    overall = round(((position - 1) + current / 100) * 100 / total)
                    progress_state["current"] = current
                    send(
                        f"PROGRESS2\t{current}\t{max(0, min(100, overall))}"
                        f"\t{clean_field(label)}"
                    )

                def report_batch(position: int, total: int, name: str) -> None:
                    progress_state["position"] = max(1, int(position))
                    progress_state["total"] = max(1, int(total))
                    progress_state["current"] = 0
                    report_dual_progress(0, name)

                def report_step(position: int, total: int, percent: int, action: str) -> None:
                    progress_state["position"] = max(1, int(position))
                    progress_state["total"] = max(1, int(total))
                    labels = {"recognize": "Riconoscimento", "invert": "Inversione",
                              "delete": "Cancellazione", "select_layer": "Selezione livello",
                              "expand": "Espansione", "contract": "Contrazione",
                              "feather": "Sfumatura", "repeat_cleanup": "Pulizia"}
                    report_dual_progress(percent, labels.get(action, action))

                previous_progress_callback = getattr(engine, "progress_callback", None)
                engine.progress_callback = lambda percent, label: report_dual_progress(percent, label)
                try:
                    result = image_batch(
                        files,
                        destination,
                        engine,
                        settings,
                        cancel,
                        progress=report_batch,
                        resume_folder=request.get("resume_folder"),
                        approve_review=bool(request.get("approve_review", False)),
                        review_output=bool(request.get("review_output", False)),
                        sources=request.get("sources"),
                        prepared_masks=request.get("prepared_masks"),
                        step_progress=report_step,
                    )
                finally:
                    engine.progress_callback = previous_progress_callback
                status = (
                    "review"
                    if result.get("review")
                    else "cancelled"
                    if result.get("cancelled")
                    else "ok"
                )
                if result.get("review"):
                    send("PROGRESS2\t100\t100\tSelezioni pronte per il controllo")
                elif not result.get("cancelled"):
                    send("PROGRESS2\t100\t100\tBatch immagini completato")
                send(
                    f"RESULT\t{status}\t"
                    f"{json.dumps(result, ensure_ascii=False, separators=(',', ':'))}"
                )
            except json.JSONDecodeError as error:
                send(
                    "RESULT\terror\t"
                    + clean_field("Richiesta batch immagini non valida: " + str(error))
                )
            except Exception as error:
                resume_context = getattr(error, "context", None)
                if resume_context is not None:
                    payload = json.dumps(
                        {
                            "error": f"{type(error).__name__}: {error}",
                            "resume_context": resume_context,
                        },
                        ensure_ascii=False,
                        separators=(",", ":"),
                    )
                    send(f"RESULT\terror\t{payload}")
                else:
                    send(f"RESULT\terror\t{clean_field(type(error).__name__ + ': ' + str(error))}")
            finally:
                with cancel_lock:
                    active_cancel[0] = None
            continue

        if command == "EXPORT_VIDEO" and len(fields) == 3:
            project_path = Path(fields[1])
            output_path = Path(fields[2])
            cancel = threading.Event()
            with cancel_lock:
                active_cancel[0] = cancel
            try:
                from video_tools import export_video_sequence

                send("PROGRESS\t0\tPreparazione esportazione MP4")
                result = export_video_sequence(
                    project_path,
                    output_path,
                    cancel,
                    progress=lambda percent, message: send(
                        f"PROGRESS\t{int(percent)}\t{clean_field(message)}"
                    ),
                )
                if result.get("cancelled"):
                    send(f"RESULT\tcancelled\t{clean_field('Esportazione video annullata')}")
                else:
                    import json

                    payload = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
                    send(f"PROGRESS\t100\tEsportazione MP4 completata")
                    send(f"RESULT\tok\t{payload}")
            except Exception as error:
                send(f"RESULT\terror\t{clean_field(type(error).__name__ + ': ' + str(error))}")
            finally:
                with cancel_lock:
                    active_cancel[0] = None
            continue

        if command == "RUN_UPSCALE" and len(fields) == 2:
            cancel = threading.Event()
            with cancel_lock:
                active_cancel[0] = cancel
            try:
                import json

                from upscale_bridge import run_upscale_request

                request = json.loads(fields[1])
                outputs = run_upscale_request(
                    request,
                    cancel,
                    report=lambda percent, label: send(
                        f"PROGRESS\t{int(percent)}\t{clean_field(label)}"
                    ),
                )
                payload = json.dumps(outputs, ensure_ascii=False, separators=(",", ":"))
                send("PROGRESS\t100\tIngrandimento completato")
                send(f"RESULT\tok\t{payload}")
            except json.JSONDecodeError as error:
                send(f"RESULT\terror\t{clean_field('Richiesta di ingrandimento non valida: ' + str(error))}")
            except Exception as error:
                status = "cancelled" if type(error).__name__ == "UpscaleBridgeCancelled" else "error"
                send(f"RESULT\t{status}\t{clean_field(type(error).__name__ + ': ' + str(error))}")
            finally:
                with cancel_lock:
                    active_cancel[0] = None
            continue

        if command == "RUN_CONTENT_FILL" and len(fields) == 2:
            cancel = threading.Event()
            with cancel_lock:
                active_cancel[0] = cancel
            try:
                import json

                from PIL import Image, ImageChops, ImageFilter
                from content_fill import reconstruct

                request = json.loads(fields[1])
                input_path = Path(request["image_path"])
                mask_path = Path(request["mask_path"])
                output_path = Path(request["output_path"])
                patch = max(3, min(31, int(request.get("patch", 7)) | 1))
                context = max(1, min(512, int(request.get("context", 96))))
                iterations = max(1, min(10, int(request.get("iterations", 5))))
                engine = request.get("engine", "Riempimento contestuale")
                method = request.get("method", "Texture e dettagli")
                sampling = request.get("sampling", "Rettangolare")
                adaptation = request.get("adaptation", "Predefinito")
                if (engine not in ("Automatico", "Standard", "PatchMatch", "Riempimento contestuale")
                        or method not in ("Texture e dettagli", "Superfici uniformi", "Navier–Stokes · linee e sfumature")
                        or sampling not in ("Auto", "Auto simile al bordo", "Rettangolare", "Personalizzata")
                        or adaptation not in ("Nessuno", "Predefinito", "Alto", "Molto alto")):
                    raise ValueError("Impostazioni del riempimento non valide.")
                blend = max(0.0, min(20.0, float(request.get("blend", 0))))
                if not input_path.is_file() or not mask_path.is_file():
                    raise FileNotFoundError("Immagine o selezione temporanea non trovata.")
                with Image.open(input_path) as source_file:
                    source = source_file.convert("RGBA")
                with Image.open(mask_path) as mask_file:
                    selection = mask_file.convert("L")
                if source.size != selection.size:
                    raise ValueError("La maschera non corrisponde all’immagine.")
                if blend:
                    selection = ImageChops.darker(selection, selection.filter(ImageFilter.GaussianBlur(blend)))

                def report(message):
                    if cancel.is_set():
                        raise RuntimeError("Riempimento annullato.")
                    send(f"PROGRESS\t0\t{clean_field(message)}")

                source_mask = None
                if sampling == "Personalizzata":
                    if not request.get("source_mask_path"):
                        raise ValueError("Scegli prima l’area sorgente personalizzata.")
                    with Image.open(request["source_mask_path"]) as donor_file:
                        source_mask = donor_file.convert("L")
                output = reconstruct(
                    source,
                    selection,
                    method=method,
                    patch=patch,
                    context=context,
                    progress=report,
                    engine=engine,
                    sampling=sampling,
                    source_mask=source_mask,
                    color_adaptation=adaptation,
                    iterations=iterations,
                )
                if request.get("target_path"):
                    with Image.open(request["target_path"]) as target_file:
                        target = target_file.convert("RGBA")
                    if target.size != selection.size:
                        raise ValueError("La maschera non corrisponde al livello attivo.")
                    # reconstruct already applied the graded selection and edge blend.
                    target.paste(output, (0, 0), selection.point(lambda value: 255 if value else 0))
                    output = target
                if cancel.is_set():
                    raise RuntimeError("Riempimento annullato.")
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output.save(output_path, format="PNG")
                send(f"PROGRESS\t100\tRiempimento completato")
                send(f"RESULT\tok\t{output.width}x{output.height}")
            except json.JSONDecodeError as error:
                send(f"RESULT\terror\t{clean_field('Richiesta di riempimento non valida: ' + str(error))}")
            except Exception as error:
                status = "cancelled" if cancel.is_set() else "error"
                send(f"RESULT\t{status}\t{clean_field(type(error).__name__ + ': ' + str(error))}")
            finally:
                with cancel_lock:
                    active_cancel[0] = None
            continue

        if command == "LIST_COMPONENTS" and len(fields) == 1:
            try:
                import json

                from external_components import COMPONENTS, component_status

                catalog = []
                total = len(COMPONENTS)
                for position, (component_id, spec) in enumerate(COMPONENTS.items(), start=1):
                    status = component_status(component_id)
                    catalog.append(
                        {
                            "id": component_id,
                            "name": spec.name,
                            "description": spec.description,
                            "size": spec.size_label,
                            "author": spec.author,
                            "license": spec.license_name,
                            "attribution": spec.attribution,
                            "source_url": spec.source_url,
                            "download_url": spec.url,
                            "sha256": spec.sha256,
                            "license_url": spec.license_url,
                            "donation_url": spec.donation_url,
                            "clarification_url": spec.clarification_url,
                            "use_note": spec.use_note,
                            "category": spec.category,
                            "status": status,
                        }
                    )
                    percent = round(position * 100 / max(total, 1))
                    send(f"PROGRESS\t{percent}\tVerifica componenti {position}/{total}")
                send(f"RESULT\tok\t{json.dumps(catalog, ensure_ascii=False, separators=(',', ':'))}")
            except Exception as error:
                send(f"RESULT\terror\t{clean_field(type(error).__name__ + ': ' + str(error))}")
            continue

        if command == "GET_GENERATION_PROFILES" and len(fields) == 1:
            try:
                import json

                import generation

                catalog = generation.load_profile_catalog()
                try:
                    saved = json.loads(generation.CONFIG.read_text(encoding="utf-8"))
                except (OSError, ValueError, TypeError):
                    saved = {}
                if not isinstance(saved, dict):
                    saved = {}
                saved_profiles = saved.get("profiles", {})
                if not isinstance(saved_profiles, dict):
                    saved_profiles = {}
                profiles = []
                for name, spec in generation.PROFILES.items():
                    entry = catalog.get(spec["id"], {})
                    installed_paths = entry.get("paths", {}) if isinstance(entry, dict) else {}
                    local_paths = saved_profiles.get(name, {})
                    if not isinstance(local_paths, dict) and any(saved.get(key) for key in generation.PATH_KEYS):
                        local_paths = saved
                    if not isinstance(local_paths, dict):
                        local_paths = {}
                    paths = {}
                    for key in generation.PATH_KEYS:
                        local_value = local_paths.get(key, "")
                        managed_value = installed_paths.get(key, "") if isinstance(installed_paths, dict) else ""
                        paths[key] = str(local_value) if local_value and Path(local_value).is_file() else str(managed_value)
                    required = ["executable", "model"]
                    if spec["kind"] != "sd":
                        required.extend(("llm", "vae"))
                    ready = all(paths.get(key) and Path(paths[key]).is_file() for key in required)
                    profiles.append(
                        {
                            "name": name,
                            "id": spec["id"],
                            "kind": spec["kind"],
                            "guide": spec.get("guide", ""),
                            "license_url": spec.get("license_url", ""),
                            "license_note": spec.get("license_note", ""),
                            "paths": paths,
                            "runtime": entry.get("runtime", {}) if isinstance(entry, dict) else {},
                            "status": "ready" if ready else entry.get("status", "incomplete"),
                            "ready": ready,
                        }
                    )
                send(f"RESULT\tok\t{json.dumps(profiles, ensure_ascii=False, separators=(',', ':'))}")
            except Exception as error:
                send(f"RESULT\terror\t{clean_field(type(error).__name__ + ': ' + str(error))}")
            continue

        if command == "RUN_GENERATION" and len(fields) == 2:
            cancel = threading.Event()
            with cancel_lock:
                active_cancel[0] = cancel
            try:
                import json
                from PIL import Image

                from generation import GenerationCancelled, generate

                request = json.loads(fields[1])
                if not isinstance(request, dict):
                    raise ValueError("La richiesta di generazione non è valida.")
                settings = request.get("settings")
                if not isinstance(settings, dict):
                    raise ValueError("Le impostazioni di generazione non sono valide.")
                mode = request.get("mode", "text")
                if mode not in ("text", "image", "structural"):
                    raise ValueError("Modalità di generazione sconosciuta.")
                source_path = request.get("source_path")
                if mode == "structural":
                    if not isinstance(source_path, str) or not Path(source_path).is_file():
                        raise ValueError("Per la modifica strutturale serve l’immagine corrente.")
                    from structural_edit_backend import default_settings, generate_edit

                    with Image.open(source_path) as source_file:
                        source = source_file.convert("RGBA")
                        structural = default_settings()
                        structural.update(settings)
                        structural["profile"] = "SD 1.5"
                        output = generate_edit(
                            structural,
                            source,
                            cancel,
                            lambda label: send(f"PROGRESS\t0\t{clean_field(label)}"),
                        )
                else:
                    source = None
                    if source_path is not None:
                        if not isinstance(source_path, str) or not Path(source_path).is_file():
                            raise ValueError("L’immagine di partenza non esiste più.")
                        with Image.open(source_path) as source_file:
                            source = source_file.convert("RGBA")

                    def report_generation(label: str) -> None:
                        import re

                        match = re.search(r"\((\d{1,3})%\)$", str(label))
                        percent = int(match.group(1)) if match else 0
                        send(f"PROGRESS\t{max(0, min(99, percent))}\t{clean_field(label)}")

                    output = generate(settings, source, cancel, report_generation)
                payload = json.dumps({"path": str(output), "mode": mode}, ensure_ascii=False, separators=(",", ":"))
                send("PROGRESS\t100\tGenerazione completata")
                send(f"RESULT\tok\t{payload}")
            except Exception as error:
                status = "cancelled" if type(error).__name__ == "GenerationCancelled" else "error"
                send(f"RESULT\t{status}\t{clean_field(type(error).__name__ + ': ' + str(error))}")
            finally:
                with cancel_lock:
                    active_cancel[0] = None
            continue

        if command in ("INSTALL_COMPONENT", "REMOVE_COMPONENT") and len(fields) == 2:
            component_id = fields[1]
            cancel = threading.Event()
            with cancel_lock:
                active_cancel[0] = cancel
            try:
                import json

                from external_components import (
                    COMPONENTS,
                    component_status,
                    install_component,
                    remove_component,
                )

                if component_id not in COMPONENTS:
                    raise ValueError("Componente non presente nel catalogo verificato.")
                spec = COMPONENTS[component_id]
                if command == "REMOVE_COMPONENT":
                    send(f"PROGRESS\t0\tRimozione di {clean_field(spec.name)}")
                    destination = remove_component(component_id)
                    status = component_status(component_id)
                    payload = {
                        "id": component_id,
                        "status": status,
                        "path": str(destination),
                    }
                    send("PROGRESS\t100\tRimozione completata")
                    send(f"RESULT\tok\t{json.dumps(payload, ensure_ascii=False, separators=(',', ':'))}")
                else:
                    last_report = [0.0, -1]

                    def report_download(downloaded: int, total: int) -> None:
                        now = time.monotonic()
                        percent = round(downloaded * 100 / total) if total > 0 else -1
                        if percent != last_report[1] or now - last_report[0] >= 0.3:
                            label = f"Scaricati {downloaded // (1024 * 1024)} MiB"
                            if total > 0:
                                label += f" / {total // (1024 * 1024)} MiB"
                                send(f"PROGRESS\t{max(0, min(100, percent))}\t{label}")
                            else:
                                send(f"PROGRESS\t0\t{label}")
                            last_report[:] = [now, percent]

                    send(f"PROGRESS\t0\tPreparazione di {clean_field(spec.name)}")
                    destination = install_component(
                        component_id,
                        progress=report_download,
                        cancel_event=cancel,
                    )
                    status = component_status(component_id)
                    payload = {
                        "id": component_id,
                        "status": status,
                        "path": str(destination),
                    }
                    send("PROGRESS\t100\tInstallazione verificata")
                    send(f"RESULT\tok\t{json.dumps(payload, ensure_ascii=False, separators=(',', ':'))}")
            except Exception as error:
                if type(error).__name__ == "DownloadCancelled":
                    send("RESULT\tcancelled\tDownload annullato")
                else:
                    send(f"RESULT\terror\t{clean_field(type(error).__name__ + ': ' + str(error))}")
            finally:
                with cancel_lock:
                    active_cancel[0] = None
            continue

        if command != "RUN_IMAGE" or len(fields) != 4:
            send("ERROR\tComando worker non valido")
            continue

        model, input_name, output_name = fields[1:]
        input_path = Path(input_name)
        output_path = Path(output_name)
        cancel = threading.Event()
        with cancel_lock:
            active_cancel[0] = cancel
        try:
            send("PROGRESS\t1\tPreparazione del worker IA")
            if engine_import_error is not None:
                raise RuntimeError(f"Engine Python non disponibile: {engine_import_error}")
            if not input_path.is_file():
                raise FileNotFoundError(f"Immagine non trovata: {input_path}")

            output_path.parent.mkdir(parents=True, exist_ok=True)
            send("PROGRESS\t10\tCaricamento immagine")
            image = image_loader(input_path)
            engine.progress_callback = lambda percent, label: send(
                f"PROGRESS\t{int(percent)}\t{clean_field(label)}"
            )
            mask = engine.predict(image, model, cancel_event=cancel)
            if cancel.is_set():
                raise InferenceCancelledError("Riconoscimento annullato.")
            mask.save(output_path, format="PNG")
            send(f"RESULT\tok\t{mask.width}x{mask.height}; maschera pronta")
        except Exception as error:
            if inference_cancelled_error and isinstance(error, inference_cancelled_error):
                output_path.unlink(missing_ok=True)
                send(f"RESULT\tcancelled\t{clean_field(error)}")
            else:
                output_path.unlink(missing_ok=True)
                send(f"RESULT\terror\t{clean_field(type(error).__name__ + ': ' + str(error))}")
        finally:
            with cancel_lock:
                active_cancel[0] = None


if __name__ == "__main__":
    raise SystemExit(main())
