"""Generate aligned machine-vision images of a machined metal flange."""

import csv
import json
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent / "synthetic_images"
SIZE = 384


def flange(seed: int, defect: str = "none") -> Image.Image:
    rng = random.Random(seed)
    pixels = []
    for y in range(SIZE):
        for x in range(SIZE):
            radius = math.hypot(x - 192, y - 192)
            if radius <= 156:
                # Concentric tool marks, directional light and sensor noise.
                brightness = 162 + 13 * math.sin(radius * 0.45) + 30 * (192 - y) / 192
                if radius > 147:
                    brightness -= 36
                color = (brightness + 3, brightness + 4, brightness + 5)
            else:
                brightness = 32 + 12 * (1 - radius / 272)
                color = (brightness - 4, brightness, brightness + 3)
            noise = rng.gauss(0, 2.5)
            pixels.append(tuple(max(0, min(255, round(c + noise))) for c in color))
    img = Image.new("RGB", (SIZE, SIZE))
    img.putdata(pixels)
    draw = ImageDraw.Draw(img)
    # Through-holes with chamfered rims.
    for cx, cy, r in (
        (192, 90, 20),
        (90, 192, 20),
        (294, 192, 20),
        (192, 294, 20),
        (192, 192, 44),
    ):
        if defect == "missing-hole" and (cx, cy) == (294, 192):
            continue
        draw.ellipse(
            (cx - r - 4, cy - r - 4, cx + r + 4, cy + r + 4), fill=(205, 209, 210)
        )
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(23, 30, 34))
        draw.arc((cx - r, cy - r, cx + r, cy + r), 12, 160, fill=(78, 85, 87), width=3)
    if defect == "scratch":
        points = [(112, 132), (138, 156), (158, 175)]
        draw.line(points, fill=(52, 58, 62), width=13)
        draw.line([(x + 5, y - 3) for x, y in points], fill=(233, 235, 234), width=3)
        draw.ellipse((151, 167, 168, 182), fill=(65, 72, 74))
    if defect == "oxidation":
        stain = Image.new("RGBA", img.size)
        sd = ImageDraw.Draw(stain)
        for _ in range(36):
            x, y = rng.randrange(248, 298), rng.randrange(238, 278)
            r = rng.randrange(5, 19)
            sd.ellipse(
                (x - r, y - r, x + r, y + r), fill=(74, 40, 17, rng.randrange(135, 235))
            )
        img = Image.alpha_composite(
            img.convert("RGBA"), stain.filter(ImageFilter.GaussianBlur(2))
        ).convert("RGB")
    return img


def generate():
    ROOT.mkdir(parents=True, exist_ok=True)
    cases = [
        ("normal-train-a", "train", "none", 1),
        ("normal-train-b", "train", "none", 2),
        ("normal-train-c", "train", "none", 3),
        ("normal-test", "test", "none", 11),
        ("scratch-test", "test", "scratch", 12),
        ("missing-hole-test", "test", "missing-hole", 13),
        ("oxidation-test", "test", "oxidation", 14),
    ]
    rows = []
    for key, split, defect, seed in cases:
        filename = key + ".png"
        flange(seed, defect).save(ROOT / filename)
        rows.append(
            {
                "inspection_id": key,
                "part_id": "FLANGE-" + key,
                "station": "V-01",
                "variant": "machined-steel",
                "split": split,
                "label": "good" if defect == "none" else "defective",
                "image_path": filename,
                "defect": defect,
            }
        )
    with (ROOT / "manifest.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    policy = {
        "version": "flange-synthetic-v1",
        "review_at": 0.065,
        "reject_at": 0.18,
        "review_capacity": 3,
        "deadline_ms": 2000,
    }
    (ROOT / "policy.json").write_text(json.dumps(policy, indent=2) + "\n")


if __name__ == "__main__":
    generate()
