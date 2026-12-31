"""Generate NSIS deletion commands for installer-owned files only."""
from pathlib import Path
import sys

stage, output = (Path(arg).resolve() for arg in sys.argv[1:3])
files = sorted(p.relative_to(stage) for p in stage.rglob("*") if p.is_file())
directories = sorted((p.relative_to(stage) for p in stage.rglob("*") if p.is_dir()),
                     key=lambda p: (-len(p.parts), str(p)))

def nsis_path(path):
    return str(path).replace("$", "$$").replace('"', '$\\"')

with output.open("w", encoding="utf-8-sig", newline="\n") as out:
    for path in files:
        out.write(f'  Delete "$INSTDIR\\{nsis_path(path)}"\n')
    for path in directories:
        out.write(f'  RMDir "$INSTDIR\\{nsis_path(path)}"\n')
