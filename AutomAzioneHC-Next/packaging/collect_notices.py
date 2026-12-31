"""Collect installed Python package license texts for the release bundle."""

from __future__ import annotations

import argparse
import sys
from importlib import metadata
from pathlib import Path
from typing import Iterable


LICENSE_PREFIXES = ("license", "copying", "notice", "patents")
TEXT_SUFFIXES = {
    "", ".txt", ".md", ".rst", ".html", ".terms", ".lesser", ".gpl",
    ".bsd", ".apache", ".mit", ".mpl", ".cddl", ".psf",
}
MAX_LICENSE_BYTES = 2 * 1024 * 1024
SUPPLEMENTAL_LICENSES = {
    "flatbuffers": "flatbuffers-LICENSE.txt",
    "spandrel": "spandrel-LICENSE.txt",
}


def _license_files(dist: metadata.Distribution) -> list[Path]:
    candidates: list[tuple[tuple[str, str], Path]] = []
    for entry in dist.files or ():
        entry_name = str(entry).replace("\\", "/")
        name = Path(entry_name).name
        lower = name.lower()
        if not any(prefix in lower for prefix in LICENSE_PREFIXES):
            continue
        if Path(name).suffix.lower() not in TEXT_SUFFIXES:
            continue
        path = Path(dist.locate_file(entry))
        try:
            if path.is_file() and path.stat().st_size <= MAX_LICENSE_BYTES:
                candidates.append(((name.casefold(), entry_name.casefold()), path))
        except OSError:
            continue

    # Include the package-relative path as a tie-breaker: many distributions
    # ship several files named LICENSE, and sorting a set by basename alone
    # leaves their output order dependent on Python's randomized hash seed.
    candidates.sort(key=lambda item: item[0])
    paths: list[Path] = []
    seen: set[Path] = set()
    for _, path in candidates:
        if path not in seen:
            seen.add(path)
            paths.append(path)
    return paths


def _license_label(dist: metadata.Distribution) -> str:
    for key in ("License-Expression", "License"):
        value = dist.metadata.get(key)
        if value and value.strip() and value.strip().casefold() not in {"unknown", "n/a"}:
            return value.strip().replace("\n", " ")
    classifiers = [
        value.removeprefix("License :: ")
        for value in dist.metadata.get_all("Classifier", [])
        if value.startswith("License :: ")
    ]
    return "; ".join(classifiers) if classifiers else "Non dichiarata nei metadati"


def _project_url(dist: metadata.Distribution) -> str | None:
    for value in dist.metadata.get_all("Project-URL", []):
        label, separator, url = value.partition(",")
        if separator and any(word in label.casefold() for word in ("source", "home", "repository")):
            return url.strip()
    return dist.metadata.get("Home-page")


def _read_text(path: Path) -> str:
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return data.decode(encoding).strip()
        except UnicodeDecodeError:
            pass
    return "[Testo licenza non decodificabile; consultare la distribuzione originale.]"


def render_notices(distributions: Iterable[metadata.Distribution], language: str = "it") -> str:
    ordered = sorted(
        distributions,
        key=lambda dist: (
            (dist.metadata.get("Name") or "").casefold(),
            dist.version,
        ),
    )
    sections = [
        "# Avvisi delle dipendenze incluse",
        "",
        "[Italiano](THIRD_PARTY_NOTICES.md) · [English](THIRD_PARTY_NOTICES_EN.md)",
        "",
        "Generato durante la build dalla metadata e dai testi di licenza delle distribuzioni Python installate nell'ambiente di rilascio. "
        "Questo elenco riguarda il runtime congelato; consultare anche `THIRD_PARTY_COMPONENTS.md` per modelli e componenti scaricabili dall'app.",
        "",
    ]
    if language == "en":
        sections = [
            "# Bundled dependency notices",
            "",
            "[Italiano](THIRD_PARTY_NOTICES.md) · [English](THIRD_PARTY_NOTICES_EN.md)",
            "",
            "Generated from the metadata and license texts of the Python distributions bundled with Next. "
            "See also THIRD_PARTY_COMPONENTS_EN.md and the licenses directory for other components.",
            "",
        ]
    for dist in ordered:
        name = dist.metadata.get("Name") or "Distribuzione senza nome"
        source = _project_url(dist)
        heading = f"## {name} {dist.version}"
        label = _license_label(dist)
        if len(label) > 240:
            label = "See license text" if language == "en" else "Consultare il testo della licenza"
        sections.extend([heading, "", f"{'Declared license' if language == 'en' else 'Licenza dichiarata'}: {label}."])
        if source:
            sections.append(f"{'Source' if language == 'en' else 'Fonte'}: {source}")
        sections.append("")
        files = _license_files(dist)
        if not files:
            supplemental_name = SUPPLEMENTAL_LICENSES.get(name.casefold())
            if supplemental_name:
                supplemental_path = Path(__file__).resolve().parent / "licenses" / supplemental_name
                if supplemental_path.is_file():
                    files = [supplemental_path]
        if not files:
            sections.extend(["No license text found in installed metadata." if language == "en" else
                             "Nessun file di licenza testuale trovato nei metadati installati.", ""])
            continue
        for path in files:
            content = _read_text(path)
            sections.extend([f"### {path.name}", "", f"```text\n{content}\n```", ""])
    return "\n".join(sections).rstrip() + "\n"


def collect_runtime_notices(language: str = "it") -> str:
    text = render_notices(metadata.distributions(), language)
    roots = {Path(sys.base_prefix), Path(sys.prefix)}
    runtime_sections: list[str] = []
    for root in sorted(roots, key=lambda path: str(path).casefold()):
        candidates = [root / "LICENSE", root / "LICENSE.txt", root / "LICENSE.md"]
        for subtree in (root / "tcl", root / "Lib" / "tcl8.6"):
            if subtree.is_dir():
                candidates.extend(subtree.rglob("license.terms"))
        for path in sorted(set(candidates), key=lambda item: str(item).casefold()):
            try:
                if path.is_file() and path.stat().st_size <= MAX_LICENSE_BYTES:
                    runtime_sections.extend(
                        [f"## Runtime Windows: {path.relative_to(root)}", "", f"```text\n{_read_text(path)}\n```", ""]
                    )
            except (OSError, ValueError):
                continue
    if runtime_sections:
        text += "\n\n" + "\n".join(runtime_sections)
    return text.rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--additional-license-file", type=Path, action="append", default=[])
    parser.add_argument("--language", choices=("it", "en"), default="it")
    args = parser.parse_args()
    text = collect_runtime_notices(args.language)
    for path in args.additional_license_file:
        path = path.resolve()
        if not path.is_file() or path.stat().st_size > MAX_LICENSE_BYTES:
            raise SystemExit(f"File licenza aggiuntivo non valido: {path}")
        text += f"\n\n## Licenza supplementare: {path.name}\n\n```text\n{_read_text(path)}\n```\n"
    args.output.write_text(text.rstrip() + "\n", encoding="utf-8", newline="\n")
    print(f"Avvisi generati: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
