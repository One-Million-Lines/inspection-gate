"""The committed flange captures are actual inputs to the image scoring workflow."""

import tempfile
import unittest
from pathlib import Path

from inspection_gate.evaluate import evaluate
from inspection_gate.vision import score_manifest

FIXTURES = Path(__file__).resolve().parents[1] / "examples/synthetic_images"


class FlangeFixtureTests(unittest.TestCase):
    def test_held_out_surface_defects(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            scores = score_manifest(
                FIXTURES / "manifest.csv", root / "model", "flange-reference-v1"
            )
            report = evaluate(scores, FIXTURES / "policy.json", root / "report")
            by_id = {row["inspection_id"]: row for row in report["observations"]}
            self.assertEqual(by_id["normal-test"]["route"], "pass")
            for key in ("scratch-test", "missing-hole-test", "oxidation-test"):
                self.assertIn(by_id[key]["route"], ("review", "reject"), key)
            self.assertEqual(report["overall"]["defective_passed"], 0)
            self.assertTrue((root / "model/reference.pgm").is_file())


if __name__ == "__main__":
    unittest.main()
