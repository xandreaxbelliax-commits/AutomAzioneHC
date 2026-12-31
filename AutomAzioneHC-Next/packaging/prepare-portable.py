"""Build a relocatable Windows runtime from an installed CPython 3.12 environment."""
import argparse
import importlib.metadata as metadata
from pathlib import Path
import shutil

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

parser = argparse.ArgumentParser()
for option in ("source", "python-base", "site-packages", "extra-site", "rust-bin", "stage"):
    parser.add_argument("--" + option, required=True, type=Path)
parser.add_argument("--runtime-only", action="store_true")
args = parser.parse_args()
source, base, site, extra, rust_bin, stage = (
    getattr(args, key).resolve()
    for key in ("source", "python_base", "site_packages", "extra_site", "rust_bin", "stage")
)
if stage.exists():
    raise SystemExit(f"Stage already exists: {stage}")
stage.mkdir(parents=True)

def ignored(directory, names):
    return [name for name in names if name in {
        "__pycache__", "site-packages", "tests", "test", "Doc", "include", "libs"
    } or name.endswith((".pyc", ".pyo", ".pdb"))]

def copy_file(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)

for name in ("DLLs", "Lib", "tcl"):
    shutil.copytree(base / name, stage / "python" / name, ignore=ignored)
for path in base.iterdir():
    if path.is_file() and (path.suffix.lower() in (".exe", ".dll") or path.name == "LICENSE.txt"):
        copy_file(path, stage / "python" / path.name)

available = {}
for location in (extra, site):
    for dist in metadata.distributions(path=[str(location)]):
        available.setdefault(canonicalize_name(dist.metadata["Name"]), (dist, location))
pending = ["Pillow", "numpy", "onnxruntime", "imageio-ffmpeg", "opencv-python-headless",
           "numba", "scipy", "PyPatchMatch", "spandrel", "torch", "torchvision", "wgpu", "pymatting"]
included = set()
while pending:
    name = canonicalize_name(pending.pop())
    if name in included:
        continue
    if name not in available:
        raise SystemExit(f"Missing runtime distribution: {name}")
    dist, location = available[name]
    included.add(name)
    for requirement in dist.requires or ():
        req = Requirement(requirement)
        if req.marker is None or req.marker.evaluate({"extra": ""}):
            pending.append(req.name)
    for entry in dist.files or ():
        src = Path(dist.locate_file(entry)).resolve()
        if not src.is_relative_to(location) or not src.is_file():
            continue
        relative = src.relative_to(location)
        if ignored(str(relative.parent), [relative.name]) or any(
            part in ("__pycache__", "tests", "test") for part in relative.parts
        ):
            continue
        copy_file(src, stage / "python" / "Lib" / "site-packages" / relative)

if not args.runtime_only:
    for name in ("Avvia-Next.exe", "automazionehc-ui-prototype.exe"):
        copy_file(rust_bin / name, stage / name)
for path in source.glob("*.py"):
    copy_file(path, stage / path.name)
for name in ("VERSION.txt", "LICENSE", "THIRD_PARTY_COMPONENTS.md", "THIRD_PARTY_COMPONENTS_EN.md"):
    copy_file(source / name, stage / name)
shutil.copytree(source / "runtime", stage / "runtime", ignore=ignored)
shutil.copytree(source / "assets", stage / "assets", ignore=ignored)
copy_file(source / "packaging" / "automazionehc.ico", stage / "assets" / "automazionehc.ico")
shutil.copytree(source / "licenses", stage / "licenses", ignore=ignored)
for path in (source / "rust_ui_prototype" / "assets" / "fonts").glob("*.txt"):
    copy_file(path, stage / "licenses" / "fonts" / path.name)
print(f"Portable stage ready, {len(included)} Python distributions: {stage}")
