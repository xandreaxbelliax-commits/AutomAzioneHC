"""Pinned, explicitly installed model files used by AutomAzioneHC-Release."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import tempfile
import threading
from typing import Callable
from urllib.request import urlopen

from app_paths import model_dir


ProgressCallback = Callable[[int, int], None]


@dataclass(frozen=True)
class ComponentSpec:
    id: str
    name: str
    description: str
    url: str
    sha256: str
    relative_path: Path
    expected_size: int | None
    size_label: str
    author: str
    license_name: str
    attribution: str
    source_url: str
    license_url: str
    donation_url: str | None = None
    use_note: str = ""
    category: str = "Scontorno"


COMPONENTS: dict[str, ComponentSpec] = {
    "inspyrenet": ComponentSpec(
        id="inspyrenet",
        name="InSPyReNet · scontorno 1024 px",
        description="Modello di riconoscimento del soggetto usato dal comando Riconosci soggetto.",
        url="https://github.com/yashmishra12/inspyrenet-onnx/releases/download/v1.0.0/inspyrenet_base.onnx",
        sha256="31b7b16a77407d0c4a0d00c6c0e2790a53dacf8c0baf0eaa8ab0cc094951d016",
        relative_path=Path("inspyrenet") / "inspyrenet_base.onnx",
        expected_size=395_399_874,
        size_label="circa 377 MiB",
        author="InSPyReNet: Taehun Kim; conversione ONNX: Yash Mishra",
        license_name="MIT",
        attribution="InSPyReNet, Taehun Kim (MIT); ONNX export by Yash Mishra (MIT).",
        source_url="https://github.com/yashmishra12/inspyrenet-onnx/releases/tag/v1.0.0",
        license_url="https://github.com/plemeri/InSPyReNet/blob/main/LICENSE",
        donation_url="https://github.com/sponsors/plemeri",
        use_note=(
            "L'app scarica il file dal rilascio ONNX indicato e ne controlla dimensione e SHA-256. "
            "I file di licenza e attribuzione devono accompagnare la distribuzione del modello."
        ),
    ),
    "birefnet-dynamic": ComponentSpec(
        id="birefnet-dynamic",
        name="BiRefNet Lite dinamico · CPU",
        description="Alternativa adattiva per il riconoscimento del soggetto, con inferenza ONNX.",
        url=(
            "https://huggingface.co/senty-au/BiRefNet_lite-ONNX-dynamic/resolve/"
            "173d635935b93839608b9b9039da8d1d212471e9/onnx/model.onnx?download=true"
        ),
        sha256="1e0da42f0fde010e32e938bad388457ecefe35806fde9d923421997861ae9391",
        relative_path=Path("birefnet-dynamic") / "model.onnx",
        expected_size=None,
        size_label="circa 181 MB",
        author="Pesi BiRefNet Lite: ZhengPeng; conversione ONNX dinamica: senty-au",
        license_name="MIT dichiarata dal progetto e dall'autore dei pesi",
        attribution="BiRefNet, Zheng Peng et al.; ONNX export by senty-au. Cite the BiRefNet paper.",
        source_url=(
            "https://huggingface.co/senty-au/BiRefNet_lite-ONNX-dynamic/commit/"
            "173d635935b93839608b9b9039da8d1d212471e9"
        ),
        license_url="https://github.com/ZhengPeng7/BiRefNet/blob/main/LICENSE",
        donation_url=None,
        use_note=(
            "L'autore conferma la licenza MIT dei pesi, ma ha anche discusso pubblicamente le condizioni "
            "dei dati di addestramento. L'installazione non costituisce una garanzia sui diritti di ogni "
            "uso commerciale: consulta le fonti collegate se questo aspetto è determinante."
        ),
    ),
    "upscale-hfa2k-span": ComponentSpec(
        id="upscale-hfa2k-span",
        name="SPAN HFA2k · illustrazioni · 2×",
        description="Ingrandimento leggero 2× per anime, disegni e illustrazioni.",
        url=(
            "https://huggingface.co/Phips/2xHFA2kSPAN/resolve/"
            "5aa99d4dc1602482550fa466c8482698910d030b/2xHFA2kSPAN.safetensors?download=true"
        ),
        sha256="616666ffaa9ccdf604e3d6b98bf1ec32c6ed08c4d36da7fed1d013843e5a45e9",
        relative_path=Path("upscale") / "2xHFA2kSPAN.safetensors",
        expected_size=8_903_384,
        size_label="circa 8,5 MiB",
        author="Philip Hofmann (Phhofm / Phips)",
        license_name="CC BY 4.0",
        attribution="Philip Hofmann, 2xHFA2kSPAN · CC BY 4.0; modello scaricato senza modifiche.",
        source_url="https://huggingface.co/Phips/2xHFA2kSPAN",
        license_url="https://creativecommons.org/licenses/by/4.0/",
        use_note=(
            "Peso safetensors fissato a una revisione immutabile e verificato con dimensione e SHA-256. "
            "La scheda ufficiale descrive un modello 2× per anime e riporta l'attribuzione dell'autore."
        ),
        category="Ingrandimento",
    ),
    "upscale-lexica-dat2": ComponentSpec(
        id="upscale-lexica-dat2",
        name="LexicaDAT2 · immagini IA · 4×",
        description="Ingrandimento pesante 4× per immagini generate con IA e texture ricostruite.",
        url=(
            "https://huggingface.co/Phips/4xLexicaDAT2_otf/resolve/"
            "18592463f6927aa4b5d368f8fbd36eb0cceab0b7/4xLexicaDAT2_otf.safetensors?download=true"
        ),
        sha256="d88ff4fa56cda009664728d20932df027544aececcd3229ade0c5690ccc02360",
        relative_path=Path("upscale") / "4xLexicaDAT2_otf.safetensors",
        expected_size=139_792_588,
        size_label="circa 133 MiB",
        author="Philip Hofmann (Phhofm / Phips)",
        license_name="CC BY 4.0",
        attribution="Philip Hofmann, 4xLexicaDAT2_otf · CC BY 4.0; modello scaricato senza modifiche.",
        source_url="https://huggingface.co/Phips/4xLexicaDAT2_otf",
        license_url="https://creativecommons.org/licenses/by/4.0/",
        use_note=(
            "Peso safetensors fissato a una revisione immutabile e verificato con dimensione e SHA-256. "
            "La scheda ufficiale lo descrive come modello 4× per immagini generate con IA."
        ),
        category="Ingrandimento",
    ),
    "upscale-realwebphoto-atd": ComponentSpec(
        id="upscale-realwebphoto-atd",
        name="ATD RealWebPhoto · foto e strutture · 4×",
        description="Ingrandimento pesante 4× per foto web, strutture e texture; può ricostruire dettagli.",
        url=(
            "https://huggingface.co/Phips/4xRealWebPhoto_v3_atd/resolve/"
            "c2a862eaffccaddf038b4f5f47370c9c73979fec/4xRealWebPhoto_v3_atd.safetensors?download=true"
        ),
        sha256="1812b76bb92e0a1af04c3cf02b7bd192acbe35abb071442026bc3827033a5412",
        relative_path=Path("upscale") / "4xRealWebPhoto_v3_atd.safetensors",
        expected_size=81_689_540,
        size_label="circa 77,9 MiB",
        author="Philip Hofmann (Phhofm / Phips)",
        license_name="CC BY 4.0",
        attribution="Philip Hofmann, 4xRealWebPhoto_v3_atd · CC BY 4.0; modello scaricato senza modifiche.",
        source_url="https://huggingface.co/Phips/4xRealWebPhoto_v3_atd",
        license_url="https://creativecommons.org/licenses/by/4.0/",
        use_note=(
            "Peso safetensors fissato a una revisione immutabile e verificato con dimensione e SHA-256. "
            "La scheda ufficiale lo descrive per foto web e degradazioni da compressione, ridimensionamento e sfocatura."
        ),
        category="Ingrandimento",
    ),
}


class DownloadCancelled(Exception):
    """Raised when the user cancels a component download."""


def get_component(component_id: str) -> ComponentSpec:
    try:
        return COMPONENTS[component_id]
    except KeyError as error:
        raise ValueError(f"Componente non presente nel catalogo: {component_id}") from error


def component_path(component_id: str, root: str | Path | None = None) -> Path:
    spec = get_component(component_id)
    base = Path(root) if root is not None else model_dir()
    path = (base / spec.relative_path).resolve()
    resolved_base = base.resolve()
    if path != resolved_base and resolved_base not in path.parents:
        raise ValueError("Il percorso del componente esce dalla cartella modelli.")
    return path


def _matches_spec(path: Path, spec: ComponentSpec) -> bool:
    if not path.is_file():
        return False
    if spec.expected_size is not None and path.stat().st_size != spec.expected_size:
        return False
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest() == spec.sha256


def verify_component(component_id: str, root: str | Path | None = None) -> bool:
    return _matches_spec(component_path(component_id, root), get_component(component_id))


def component_status(component_id: str, root: str | Path | None = None) -> str:
    path = component_path(component_id, root)
    if not path.exists():
        return "missing"
    return "installed" if verify_component(component_id, root) else "corrupt"


def install_component(
    component_id: str,
    root: str | Path | None = None,
    *,
    progress: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
    chunk_size: int = 1024 * 1024,
) -> Path:
    """Download one pinned model and atomically install it after hash checks."""
    spec = get_component(component_id)
    destination = component_path(component_id, root)
    if _matches_spec(destination, spec):
        return destination

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    cancel = cancel_event or threading.Event()
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", prefix=destination.name + ".", suffix=".part", dir=destination.parent, delete=False
        ) as target:
            temporary_path = Path(target.name)
            with urlopen(spec.url, timeout=30) as response:
                try:
                    total = int(response.headers.get("Content-Length", "0"))
                except (AttributeError, TypeError, ValueError):
                    total = 0
                downloaded = 0
                digest = hashlib.sha256()
                while True:
                    if cancel.is_set():
                        raise DownloadCancelled("Installazione annullata.")
                    block = response.read(chunk_size)
                    if not block:
                        break
                    target.write(block)
                    digest.update(block)
                    downloaded += len(block)
                    if progress is not None:
                        progress(downloaded, total)
                target.flush()
                os.fsync(target.fileno())

        if cancel.is_set():
            raise DownloadCancelled("Installazione annullata.")
        if spec.expected_size is not None and downloaded != spec.expected_size:
            raise ValueError(
                f"Dimensione non valida per {spec.name}: ricevuti {downloaded} byte, "
                f"attesi {spec.expected_size}."
            )
        if digest.hexdigest() != spec.sha256:
            raise ValueError(f"Il file di {spec.name} non supera il controllo hash SHA-256.")
        os.replace(temporary_path, destination)
        temporary_path = None
        return destination
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
