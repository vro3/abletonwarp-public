import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from release_inputs import check_engine_sources, engine_sources


class ReleaseInputs(unittest.TestCase):
    def test_stale_engine_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "scripts").mkdir()
            (root / "scripts/timing.py").write_text("original")
            (root / "scripts/template.als").write_bytes(b"template")
            internal = root / "engine/_internal"
            internal.mkdir(parents=True)
            with self.assertRaises(ValueError):
                check_engine_sources(internal.parent, root)
            (internal / "engine-source.json").write_text(json.dumps(engine_sources(root)))
            check_engine_sources(internal.parent, root)
            (root / "scripts/timing 2.py").write_text("unrelated duplicate")
            check_engine_sources(internal.parent, root)
            (root / "scripts/timing.py").write_text("fixed")
            with self.assertRaises(ValueError):
                check_engine_sources(internal.parent, root)

if __name__ == "__main__":
    unittest.main()
