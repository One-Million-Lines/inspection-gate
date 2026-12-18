import csv
import json
from pathlib import Path
import tempfile
import unittest

from inspection_gate.evaluate import Policy, evaluate, validate_rows
from inspection_gate.vision import image_demo, score_image, synthetic_image, score_manifest, save_pgm

ROOT = Path(__file__).resolve().parents[1]


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.policy = Policy.from_json(json.loads((ROOT / "examples/policy.json").read_text()))

    def test_threshold_boundaries(self):
        self.assertEqual([self.policy.route(s) for s in (0.39, 0.4, 0.79, 0.8, None)],
                         ["pass", "review", "review", "reject", "error"])

    def test_invalid_policy(self):
        with self.assertRaises(ValueError):
            Policy.from_json({"version": "v1", "review_at": 0.8, "reject_at": 0.4, "review_capacity": 10, "deadline_ms": 50})

    def test_fixture_counts(self):
        with tempfile.TemporaryDirectory() as folder:
            r = evaluate(ROOT / "examples/scores.csv", ROOT / "examples/policy.json", Path(folder))
            self.assertEqual(r["overall"]["count"], 120)
            self.assertEqual(r["overall"]["defective_passed"], 6)
            self.assertEqual(r["overall"]["good_rejected"], 3)
            self.assertEqual(r["overall"]["review_demand"], 12)
            self.assertEqual(r["review_overflow"], 2)
            self.assertTrue((Path(folder) / "index.html").is_file())

    def test_missing_score_and_late_results_require_review(self):
        with (ROOT / "examples/scores.csv").open() as f:
            rows = list(csv.DictReader(f))[:2]
        rows[0]["score"] = "NaN"
        rows[1]["latency_ms"] = "51"
        self.assertEqual([r["route"] for r in validate_rows(rows, self.policy, "test")], ["error", "error"])

    def test_duplicate_is_rejected(self):
        with (ROOT / "examples/scores.csv").open() as f:
            row = next(csv.DictReader(f))
        with self.assertRaisesRegex(ValueError, "duplicate inspection_id"):
            validate_rows([row, row], self.policy, "test")

    def test_image_manifest_scores_and_leakage(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            normal, defect = root / "normal.pgm", root / "defect.pgm"
            save_pgm(normal, synthetic_image(1))
            save_pgm(defect, synthetic_image(2, "scratch"))
            manifest = root / "manifest.csv"
            header = "inspection_id,part_id,station,variant,split,label,image_path\n"
            manifest.write_text(header + "A,P1,S,V,train,good,normal.pgm\nB,P2,S,V,test,defective,defect.pgm\n")
            path = score_manifest(manifest, root / "model", "reference-v1")
            with path.open() as stream:
                scored = list(csv.DictReader(stream))
            self.assertEqual(len(scored), 1)
            self.assertGreater(float(scored[0]["score"]), 0.35)
            manifest.write_text(header + "A,P1,S,V,train,good,normal.pgm\nB,P2,S,V,test,defective,normal.pgm\n")
            with self.assertRaisesRegex(ValueError, "different splits"):
                score_manifest(manifest, root / "model", "reference-v1")

    def test_real_pixel_computation(self):
        reference = synthetic_image(1)
        self.assertLess(score_image(synthetic_image(2), reference), 0.1)
        self.assertGreater(score_image(synthetic_image(2, "scratch"), reference), 0.35)
        with tempfile.TemporaryDirectory() as folder:
            result = image_demo(Path(folder))
            self.assertEqual(result["overall"]["count"], 36)
            self.assertEqual(result["overall"]["defective_passed"], 0)
            self.assertTrue((Path(folder) / "images/frame-000.pgm").is_file())


if __name__ == "__main__":
    unittest.main()
