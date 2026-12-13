import importlib.metadata
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


MODULE_PATH = Path(__file__).resolve().parents[1] / "packaging" / "collect_notices.py"
SPEC = importlib.util.spec_from_file_location("collect_notices", MODULE_PATH)
collect_notices = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(collect_notices)


class CollectNoticesTests(unittest.TestCase):
    def test_license_paths_with_same_name_have_stable_order_across_processes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            for entry in (Path("a/LICENSE"), Path("b/LICENSE")):
                (root / entry).parent.mkdir()
                (root / entry).write_text(entry.as_posix(), encoding="utf-8")

            script = """
import importlib.util
from pathlib import Path
import sys

module_path, root_path = map(Path, sys.argv[1:])
spec = importlib.util.spec_from_file_location('collect_notices', module_path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class FakeDistribution:
    files = [Path('a/LICENSE'), Path('b/LICENSE')]
    def locate_file(self, entry):
        return root_path / entry

for path in module._license_files(FakeDistribution()):
    print(path.relative_to(root_path).as_posix())
"""
            outputs = []
            for seed in range(1, 17):
                env = os.environ.copy()
                env["PYTHONHASHSEED"] = str(seed)
                result = subprocess.run(
                    [sys.executable, "-c", script, str(MODULE_PATH), str(root)],
                    check=True,
                    capture_output=True,
                    text=True,
                    env=env,
                )
                outputs.append(result.stdout.splitlines())

            self.assertEqual(outputs, [["a/LICENSE", "b/LICENSE"]] * 16)

    def test_prefixed_native_license_files_are_collected(self):
        distribution = importlib.metadata.distribution("PyPatchMatch")

        names = {path.name for path in collect_notices._license_files(distribution)}

        self.assertIn("opencv-LICENSE", names)
        self.assertIn("flatbuffers-LICENSE.txt", names)
        self.assertIn("SoftFloat-COPYING.txt", names)
        self.assertIn("zlib-LICENSE", names)

    def test_supplemental_runtime_licenses_are_included(self):
        distributions = [
            importlib.metadata.distribution("flatbuffers"),
            importlib.metadata.distribution("spandrel"),
        ]

        rendered = collect_notices.render_notices(distributions)

        self.assertIn("[English](THIRD_PARTY_NOTICES_EN.md)", rendered)
        self.assertIn("## flatbuffers 25.12.19", rendered)
        self.assertIn("FlatBuffers Python runtime 25.12.19", rendered)
        self.assertIn("## spandrel 0.4.2", rendered)
        self.assertIn("Copyright (c) 2024 The ChaiNNer Organization", rendered)
        self.assertNotIn("Nessun file di licenza testuale trovato", rendered)


if __name__ == "__main__":
    unittest.main()
