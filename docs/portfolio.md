# AI.DATA.VISION industrial engineering portfolio

Three independently runnable reference implementations share a fictional PCB production line and a common inspection identity. The projects support the [AI.DATA.VISION industrial vision, architecture and ML readiness offerings](https://ai-data-vision.fragrant-poetry-678a.workers.dev/).

| Repository | Responsibility |
| --- | --- |
| [inspection-gate](https://github.com/One-Million-Lines/inspection-gate) | Evaluate a frozen inspection decision policy, estimate review demand, inspect misses and measure observed processing time |
| [part-trace-replay](https://github.com/One-Million-Lines/part-trace-replay) | Reconstruct a product timeline from MES, inspection and quality records with repeatable reconciliation |
| [station-shadow](https://github.com/One-Million-Lines/station-shadow) | Compare baseline and candidate prediction exports before a model release, including a local rollback rehearsal |

```mermaid
flowchart LR
  A[Camera and model] --> B[Inspection Gate]
  B --> E[Proposed decision]
  M[MES] --> C[Part Trace Replay]
  E --> C
  Q[Quality review] --> C
  A --> D[Station Shadow]
  D --> R[Release recommendation]
  R -. approved model and policy .-> A
```

## Reproduce the portfolio

Clone each project into sibling folders. Every project can be run from its own root with Python 3.10 or newer, without network access or mandatory third-party packages.

```bash
# In inspection-gate
python -m inspection_gate evaluate examples/scores.csv --policy examples/policy.json --out output/shift

# In part-trace-replay
python -m part_trace_replay replay examples --mapping examples/mapping.json --out output/replay
python -m part_trace_replay show output/replay/replay.json PCB-001

# In station-shadow
python -m station_shadow compare ../inspection-gate/examples/scores.csv examples/regression.csv --policy examples/policy.json --out output/regression
```

The final command returns code 1 because the sample candidate has an intentional station regression. Use `examples/passing.csv` for a passing run.

## Data boundaries

The three projects reuse inspection_id, part_id, station, variant, model_version and policy_version as linking context. Inspection Gate and Station Shadow consume the same example score file, with verified labels supplied offline. Part Trace Replay uses selected fictional IDs from that example and adds original production, reinspection and human-review events; the genealogy sample is a separate fault-injection scenario. Decisions remain attributable to the corresponding inspection event and final quality decisions have their own IDs.

The included data is synthetic. Inspection Gate also runs a real grayscale pixel computation on generated targets. No client records or production accuracy results are included. The tools produce reproducible offline evidence; actual plant acceptance, live interfaces and production release authorization depend on a project-specific validation process.

## Contributor workflow

Each project includes MIT licensing, a Python package entry point, example data, a browser-readable report, a versioned contract, tests and a CI workflow. Use the GitHub topic [ai-data-vision](https://github.com/topics/ai-data-vision) to find the collection.
