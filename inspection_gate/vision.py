"""A reproducible classical vision baseline on generated inspection targets."""
from __future__ import annotations

import csv
from pathlib import Path
import random
from statistics import median
from time import perf_counter

from .common import write_json
from .evaluate import evaluate

SIZE = 48
PIXELS = SIZE * SIZE


def synthetic_image(seed: int, defect: str = "none", glare: bool = False) -> list[int]:
    """Generate a grayscale metal plate with two circular holes and optional defects."""
    rng = random.Random(seed)
    pixels = []
    for y in range(SIZE):
        for x in range(SIZE):
            plate = 5 <= x < 43 and 7 <= y < 41
            hole = any((x - cx)**2 + (y - 24)**2 < 5**2 for cx in (15, 33))
            v = 155 if plate and not hole else 35
            if defect == "scratch" and 20 <= x < 28 and 13 <= y < 17:
                v = 45
            if defect == "missing-hole" and (x - 33)**2 + (y - 24)**2 < 5**2:
                v = 155
            if glare and 20 <= x < 28 and 13 <= y < 17:
                v += 65
            pixels.append(max(0, min(255, v + rng.randint(-6, 6))))
    return pixels


def score_image(image: list[int], reference: list[int]) -> float:
    """Maximum 4x4 local mean absolute residual, scaled to [0, 1]."""
    if len(image) != PIXELS or len(reference) != PIXELS:
        raise ValueError("expected two aligned 48x48 grayscale images")
    return max(sum(abs(image[(y+dy)*SIZE+x+dx] - reference[(y+dy)*SIZE+x+dx])
                   for dy in range(4) for dx in range(4)) / (16 * 255)
               for y in range(SIZE-3) for x in range(SIZE-3))


def save_pgm(path: Path, pixels: list[int]) -> None:
    path.write_bytes(f"P5\n{SIZE} {SIZE}\n255\n".encode() + bytes(pixels))


def image_demo(output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    images = output / "images"
    images.mkdir(exist_ok=True)
    training = [synthetic_image(i) for i in range(10)]
    reference = [round(median(v)) for v in zip(*training)]
    save_pgm(images / "reference.pgm", reference)
    policy = output / "policy.json"
    # Thresholds defined for the generated example; no production calibration implied.
    write_json(policy, {"version": "synthetic-image-v1", "review_at": 0.12,
                        "reject_at": 0.35, "review_capacity": 6, "deadline_ms": 1000})
    rows = []
    for i in range(36):
        defect = "scratch" if i % 7 == 0 else "missing-hole" if i % 11 == 0 else "none"
        glare = i % 5 == 0 and defect == "none"
        image = synthetic_image(100 + i, defect, glare)
        filename = f'frame-{i:03}.pgm'
        save_pgm(images / filename, image)
        start = perf_counter()
        score = score_image(image, reference)
        elapsed = (perf_counter() - start) * 1000
        rows.append({"inspection_id": f"IMG-{i:03}", "part_id": f"PLATE-{i:03}", "station": "BENCH",
                     "variant": "glare" if glare else "standard", "model_version": "local-residual-v1",
                     "split": "test", "score": f"{score:.8f}", "label": "good" if defect == "none" else "defective",
                     "latency_ms": f"{elapsed:.5f}", "evidence_ref": f"images/{filename}"})
    scores = output / "scores.csv"
    with scores.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return evaluate(scores, policy, output)


def read_image(path: Path) -> list[int]:
    """Read a P5 PGM file or (with the optional Pillow extra) a common image format.

    PGM input uses a simple header with dimensions and max value on separate
    lines, as written by save_pgm. Other formats are resized to 48x48.
    """
    if path.suffix.lower() == ".pgm":
        with path.open("rb") as stream:
            header = stream.readline().strip()
            dims = stream.readline().strip()
            maxval = stream.readline().strip()
            pixels = list(stream.read())
        if header != b"P5" or dims != b"48 48" or maxval != b"255" or len(pixels) != PIXELS:
            raise ValueError(f"{path}: expected binary P5, 48x48, maxval 255")
        return pixels
    try:
        from PIL import Image
    except ImportError as exc:
        raise ValueError("PNG/JPEG/TIFF images require the optional images extra: pip install '.[images]'") from exc
    with Image.open(path) as source:
        image = source.convert("L").resize((SIZE, SIZE), Image.Resampling.BILINEAR)
        return list(image.getdata())


def score_manifest(manifest: Path, output: Path, model_version: str) -> Path:
    """Fit a median reference to normal training captures, score separate inputs."""
    from .common import read_csv, digest

    rows = read_csv(manifest)
    required = {"inspection_id", "part_id", "station", "variant", "split", "label", "image_path"}
    if not rows or required - rows[0].keys():
        raise ValueError(f"manifest requires {', '.join(sorted(required))}")
    seen = set()
    training_parts = {r["part_id"] for r in rows if r["split"] == "train"}
    eval_parts = {r["part_id"] for r in rows if r["split"] != "train"}
    if training_parts & eval_parts:
        raise ValueError("part_id shared between train and evaluation; split related captures together")
    training, pending = [], []
    image_splits = {}
    for row in rows:
        if not row["inspection_id"] or row["inspection_id"] in seen:
            raise ValueError("manifest has empty or duplicate inspection_id")
        seen.add(row["inspection_id"])
        path = (manifest.parent / row["image_path"]).resolve()
        checksum = digest(path)
        if checksum in image_splits and image_splits[checksum] != row["split"]:
            raise ValueError("same image bytes appear in different splits")
        image_splits[checksum] = row["split"]
        if row["split"] == "train":
            if row["label"] != "good":
                raise ValueError("reference training requires verified good images")
            training.append(read_image(path))
        elif row["split"] in ("calibration", "test"):
            pending.append((row, path))
        else:
            raise ValueError("split must be train, calibration or test")
    if not training or not pending:
        raise ValueError("need good training captures and evaluation captures")
    reference = [round(median(v)) for v in zip(*training)]
    output.mkdir(parents=True, exist_ok=True)
    save_pgm(output / "reference.pgm", reference)
    scored = []
    for row, path in pending:
        image = read_image(path)
        start = perf_counter()
        score = score_image(image, reference)
        elapsed = (perf_counter() - start) * 1000
        scored.append({**row, "model_version": model_version, "score": f"{score:.8f}",
                       "latency_ms": f"{elapsed:.6f}", "evidence_ref": row["image_path"]})
    scores = output / "scores.csv"
    with scores.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(scored[0]))
        writer.writeheader()
        writer.writerows(scored)
    write_json(output / "model.json", {"method": "median reference / peak 4x4 residual", "model_version": model_version,
                "manifest_sha256": digest(manifest), "reference_sha256": digest(output / "reference.pgm"),
                "training_count": len(training), "scored_count": len(scored), "image_sha256": image_splits})
    return scores
