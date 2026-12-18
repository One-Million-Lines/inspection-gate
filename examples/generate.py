"""Generate the fictional PCB shift used across the three projects."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIELDNAMES = ["inspection_id", "part_id", "station", "variant", "model_version", "policy_version",
              "split", "score", "label", "latency_ms", "evidence_ref"]


def rows():
    for s in (1, 2, 3):
        for i in range(40):
            defective = i < 8
            # Baseline misses two defects at each station. A handful of good
            # observations score high enough for review or rejection.
            score = (0.25 if i < 2 else 0.85 if i < 6 else 0.55) if defective else (0.85 if i == 8 else 0.55 if i < 11 else 0.15)
            n = (s - 1) * 40 + i + 1
            yield {"inspection_id": f"PCB-INSP-{n:03}", "part_id": f"PCB-{n:03}", "station": f"ST-{s:02}",
                   "variant": "matte" if s != 3 else "gloss", "model_version": "baseline-v1", "policy_version": "shift-v1",
                   "split": "test", "score": score, "label": "defective" if defective else "good",
                   "latency_ms": 18 + i % 5, "evidence_ref": f"synthetic://pcb/{n:03}"}


if __name__ == "__main__":
    with (ROOT / "scores.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDNAMES, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows())
