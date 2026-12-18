"""Command-line interface."""
import argparse
from pathlib import Path
import sys

from .evaluate import evaluate


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate industrial visual inspection decisions.")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("evaluate", help="Evaluate scores with a frozen JSON policy")
    run.add_argument("scores", type=Path)
    run.add_argument("--policy", type=Path, required=True)
    run.add_argument("--out", type=Path, required=True)
    run.add_argument("--split", default="test")
    vision = sub.add_parser("image-demo", help="Generate and evaluate synthetic grayscale images")
    vision.add_argument("--out", type=Path, required=True)
    scan = sub.add_parser("score-images", help="Fit and score a local image manifest")
    scan.add_argument("manifest", type=Path)
    scan.add_argument("--model-version", required=True)
    scan.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "score-images":
            from .vision import score_manifest
            path = score_manifest(args.manifest, args.out, args.model_version)
            print(f"Scores: {path}")
            return 0
        if args.command == "image-demo":
            from .vision import image_demo
            result = image_demo(args.out)
        else:
            result = evaluate(args.scores, args.policy, args.out, args.split)
        print(f"Evaluated {result['overall']['count']} observations. Report: {args.out / 'index.html'}")
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"inspection-gate: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
