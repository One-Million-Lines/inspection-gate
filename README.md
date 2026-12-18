# Inspection Gate

**Industrial computer vision · feasibility evaluation**

[AI.DATA.VISION](https://ai-data-vision.fragrant-poetry-678a.workers.dev/) · MIT · Python 3.10+

Turn inspection scores into a decision report that a quality engineer can evaluate before a line pilot. Compare defect escapes, good parts rejected, operator review demand and observed timing across stations and product variants.

An anomaly detector can score well on a benchmark while overwhelming a manual review queue. Inspection Gate evaluates the proposed routing policy with explicit thresholds, independent labels, and an operational timing budget.

## Quick start

From a checkout, using Python 3.10+ (the core has zero third-party dependencies):

```bash
python -m inspection_gate evaluate examples/scores.csv --policy examples/policy.json --out output/shift
python -m inspection_gate image-demo --out output/vision
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
```

Open `output/shift/index.html` or `output/vision/index.html` in a browser. The HTML reports are portable and require no server. The JSON export retains the full observations, policy, input hashes and group metrics.

[Example report](docs/example-report.html) · [Decision and data contract](docs/contract.md) · [Portfolio architecture](docs/portfolio.md)

For a command-line installation, run `python -m pip install .` in a virtual environment and replace `python -m inspection_gate` with `inspection-gate`.

## Example scenario

The included **synthetic** PCB fixture has 120 inspections across three stations, including 24 verified defective observations. With the predefined policy, six defective observations pass, three good observations are rejected, and 12 need review against 10 review slots. The example highlights the cost of false rejects and the need to investigate escapes before a go/no-go decision.

| Input | Example |
| --- | --- |
| Review threshold | 0.4 |
| Reject threshold | 0.8 |
| Review capacity | 10 observations over the evaluated window |
| Processing deadline | 50 ms |

```mermaid
flowchart LR
  A[Scores and verified labels] --> B[Frozen versioned policy]
  B --> P[Pass]
  B --> R[Operator review]
  B --> X[Reject]
  B --> E[Error or timeout]
  P --> M[Evaluation report]
  R --> M
  X --> M
  E --> M
```

## Score images with the reference baseline

The `image-demo` command creates grayscale plates, simulated scratches, missing holes and glare. It fits a median reference from 10 normal generated captures, runs a real local pixel-based residual calculation on 36 held-out generated images, and records observed processing time. Images are saved as PGM files and evidence references are included in the report.

For your own aligned, consistently framed images, prepare a local CSV manifest:

```csv
inspection_id,part_id,station,variant,split,label,image_path
T-001,TRAIN-001,ST-01,matte,train,good,images/normal-1.png
C-001,CAL-001,ST-01,matte,calibration,good,images/cal-1.png
E-001,TEST-001,ST-01,matte,test,defective,images/defect-1.png
```

```bash
python -m pip install '.[images]'
inspection-gate score-images manifest.csv --model-version reference-v1 --out output/model
inspection-gate evaluate output/model/scores.csv --split calibration --policy examples/policy.json --out output/calibration
inspection-gate evaluate output/model/scores.csv --split test --policy examples/policy.json --out output/test
```

Use the calibration results to choose and freeze a policy before evaluating the test split. Exact duplicate image bytes and shared train/evaluation part IDs are rejected. Group related captures across splits before fitting. The manifest scorer is a classical reference-image baseline with fixed 48×48 grayscale preprocessing. It does not perform geometric registration; real defects can disappear when downsampled. For learned vision methods export their predictions into the same score CSV, for example PatchCore through [Anomalib](https://github.com/open-edge-platform/anomalib). A useful public dataset for further investigation is [VisA](https://github.com/amazon-science/spot-diff), subject to its attribution terms.

## Engineering use

- Measure error rates at frozen thresholds and inspect exceptions by ID.
- Report sample rates and nominal Wilson intervals, including their denominators and missing labels.
- Compare operator capacity and observed inference timing for the evaluated window.
- Preserve raw outcomes in JSON and link to provenance from the report.
- Pass inspection IDs and model/policy versions to [Part Trace Replay](https://github.com/One-Million-Lines/part-trace-replay).
- Compare baseline and candidate predictions with [Station Shadow](https://github.com/One-Million-Lines/station-shadow).

The included fixture is fictional and the image experiment uses generated targets. This release is an offline evaluation toolkit. Production acceptance requires representative independent samples, measurement of complete camera-to-decision latency, calibrated operating thresholds, and plant-specific approval. Review outcomes remain unresolved until a qualified reviewer supplies a decision.

## Machined-flange inspection fixtures

| Normal flange | Scratch | Missing hole | Oxidation |
| --- | --- | --- | --- |
| ![Normal flange](examples/synthetic_images/normal-test.png) | ![Scratch](examples/synthetic_images/scratch-test.png) | ![Missing hole](examples/synthetic_images/missing-hole-test.png) | ![Oxidation](examples/synthetic_images/oxidation-test.png) |

Three distinct normal training PNGs and four held-out inspection PNGs represent an aligned machined flange. The test scores the images through the median-reference model, verifies that the healthy sample passes, and checks that each of the three defect types reaches review or reject.

All images are deterministic, procedurally generated test fixtures with explicit expected results. They do not represent photographs of customer equipment. The images, manifest and generation script are committed to the repository.

```bash
python -m pip install -r requirements-test.txt
python -m inspection_gate score-images examples/synthetic_images/manifest.csv --model-version flange-reference-v1 --out output/flange-model
python -m inspection_gate evaluate output/flange-model/scores.csv --policy examples/synthetic_images/policy.json --out output/flange-report
python -m unittest discover -s tests -v
```

The source generator can be run with `python -m examples.generate_synthetic_images` from the repository root. Existing committed fixtures can be tested without regenerating them. See the manifest under `examples/synthetic_images/` for sample-level context and expected results.

## License

MIT. See [LICENSE](LICENSE). The example inputs are generated by the repository and contain no customer data.
