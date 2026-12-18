"""Evaluate a frozen two-threshold inspection policy against labeled observations."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import math
from pathlib import Path
from typing import Any

from .common import digest, metric, number, percentile, ratio, read_csv, read_json, report, table, text, write_json

REQUIRED = {"inspection_id", "part_id", "station", "variant", "model_version", "split", "score", "label", "latency_ms"}
ROUTES = ("pass", "review", "reject", "error")
LABELS = ("good", "defective", "unknown")


@dataclass(frozen=True)
class Policy:
    version: str
    review_at: float
    reject_at: float
    review_capacity: int
    deadline_ms: float

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> Policy:
        review = number(data["review_at"], "review_at", 0, 1)
        reject = number(data["reject_at"], "reject_at", 0, 1)
        if review >= reject:
            raise ValueError("review_at must be less than reject_at")
        capacity = number(data["review_capacity"], "review_capacity")
        if not capacity.is_integer() or not isinstance(data["version"], str) or not data["version"].strip():
            raise ValueError("policy requires an integer capacity and nonempty version")
        return cls(data["version"], review, reject, int(capacity), number(data["deadline_ms"], "deadline_ms", 0.001))

    def route(self, score: float | None) -> str:
        if score is None:
            return "error"
        if score >= self.reject_at:
            return "reject"
        return "review" if score >= self.review_at else "pass"


def wilson_interval(events: int, total: int) -> list[float] | None:
    """Nominal 95% Wilson interval for independent Bernoulli observations."""
    if not total:
        return None
    z = 1.95996398454
    p = events / total
    denominator = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denominator
    half = z * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total) / denominator
    return [max(0, center - half), min(1, center + half)]


def measurements(rows: list[dict[str, Any]], deadline: float) -> dict[str, Any]:
    matrix = {label: {route: 0 for route in ROUTES} for label in LABELS}
    for row in rows:
        matrix[row["label"]][row["route"]] += 1
    good, defective = matrix["good"], matrix["defective"]
    durations = [r["latency_ms"] for r in rows if r["latency_ms"] is not None]
    volume = sum(matrix[label]["review"] + matrix[label]["error"] for label in LABELS)
    return {
        "count": len(rows), "matrix": matrix, "review_demand": volume,
        "defective_passed": defective["pass"], "good_rejected": good["reject"],
        "escape_rate": ratio(defective["pass"], sum(defective.values())),
        "false_reject_rate": ratio(good["reject"], sum(good.values())),
        "escape_rate_wilson95": wilson_interval(defective["pass"], sum(defective.values())),
        "false_reject_wilson95": wilson_interval(good["reject"], sum(good.values())),
        "review_rate": ratio(volume, len(rows)),
        "unknown_labels": sum(matrix["unknown"].values()),
        "inference_errors": sum(matrix[label]["error"] for label in LABELS),
        "timed_count": len(durations), "p50_ms": percentile(durations, 0.5),
        "p95_ms": percentile(durations, 0.95), "deadline_misses": sum(v > deadline for v in durations),
    }


def validate_rows(raw: list[dict[str, str]], policy: Policy, split: str) -> list[dict[str, Any]]:
    if not raw or REQUIRED - raw[0].keys():
        raise ValueError(f"CSV must contain {', '.join(sorted(REQUIRED))}")
    seen: set[str] = set()
    selected = []
    for index, row in enumerate(raw, start=2):
        for key in REQUIRED - {"score", "label", "latency_ms"}:
            if not row[key].strip():
                raise ValueError(f"row {index}: empty {key}")
        key = row["inspection_id"]
        if key in seen:
            raise ValueError(f"duplicate inspection_id {key}")
        seen.add(key)
        if row["split"] != split:
            continue
        label = row["label"].strip().lower() or "unknown"
        if label not in LABELS:
            raise ValueError(f"{key}: invalid label {label}")
        errors = []
        try:
            score = number(row["score"], "score", 0, 1)
        except ValueError as exc:
            score = None
            errors.append(str(exc))
        try:
            latency = number(row["latency_ms"], "latency_ms")
        except ValueError as exc:
            latency = None
            errors.append(str(exc))
        route = policy.route(score)
        if latency is None or latency > policy.deadline_ms:
            route = "error"
            errors.append("missing timing or deadline exceeded")
        selected.append({**row, "score": score, "label": label, "latency_ms": latency,
                         "route": route, "errors": errors})
    if not selected:
        raise ValueError(f"no rows for split {split!r}")
    if len({r["model_version"] for r in selected}) != 1:
        raise ValueError("evaluate one model version at a time")
    return selected


def evaluate(input_path: Path, policy_path: Path, output: Path, split: str = "test") -> dict[str, Any]:
    policy = Policy.from_json(read_json(policy_path))
    rows = validate_rows(read_csv(input_path), policy, split)
    groups = defaultdict(list)
    for row in rows:
        groups[(row["station"], row["variant"])].append(row)
    overall = measurements(rows, policy.deadline_ms)
    result = {
        "schema_version": 1, "split": split, "model_version": rows[0]["model_version"],
        "inputs": {"scores_sha256": digest(input_path), "policy_sha256": digest(policy_path)},
        "policy": policy.__dict__, "overall": overall,
        "review_overflow": max(0, overall["review_demand"] - policy.review_capacity),
        "groups": [{"station": s, "variant": v, **measurements(group, policy.deadline_ms)}
                   for (s, v), group in sorted(groups.items())],
        "observations": rows,
    }
    write_json(output / "evaluation.json", result)
    html_report(output / "index.html", result)
    return result


def percentage(r: float | None) -> str:
    return "n/a" if r is None else f"{r:.1%}"


def html_report(path: Path, result: dict[str, Any]) -> None:
    m = result["overall"]
    p = result["policy"]
    body = '<div class="metrics">' + metric("Defective passed", m["defective_passed"], percentage(m["escape_rate"])) + metric("Good rejected", m["good_rejected"], percentage(m["false_reject_rate"])) + metric("Review / error demand", f'{m["review_demand"]} / {p["review_capacity"]}', f'{result["review_overflow"]} over capacity') + metric("P95 reported latency", f'{m["p95_ms"]} ms', f'{m["deadline_misses"]} deadline misses') + "</div>"
    body += "<h2>Proposed routing by verified condition</h2>" + table(["Condition", *ROUTES], [[l, *(m["matrix"][l][r] for r in ROUTES)] for l in LABELS])
    body += "<h2>Station and product variant</h2>" + table(
        ["Station", "Variant", "Parts", "Escapes", "False rejects", "Review demand", "P95 ms"],
        [[g["station"], g["variant"], g["count"], g["defective_passed"], g["good_rejected"], g["review_demand"], g["p95_ms"]] for g in result["groups"]])
    exceptions = [r for r in result["observations"] if r["route"] in ("review", "error") or (r["route"] == "pass" and r["label"] == "defective") or (r["route"] == "reject" and r["label"] == "good")]
    body += "<h2>Exception examples (first 50)</h2>" + table(["Inspection", "Part", "Label", "Score", "Route", "Evidence"], [[r["inspection_id"], r["part_id"], r["label"], r["score"], r["route"], r.get("evidence_ref", "")] for r in exceptions[:50]])
    body += f"<h2>Evaluation configuration</h2><p>Model <code>{text(result['model_version'])}</code> · policy <code>{text(p['version'])}</code> · split <code>{text(result['split'])}</code>. Review ≥ {p['review_at']}, reject ≥ {p['reject_at']}, deadline {p['deadline_ms']} ms.</p><p>Missing labels: {m['unknown_labels']}. Errors require human handling. Reviews are unresolved. Rates describe this input sample and do not establish factory prevalence.</p>"
    report(path, "Inspection Gate", "Inspection policy evaluation", f"{m['count']:,} observations · {result['split']} split · offline evaluation", body)
