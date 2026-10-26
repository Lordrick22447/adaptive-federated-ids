"""Per-class re-evaluation of the six controlled Flower runs (no training).

Loads each run's saved global_model.pt, evaluates it on the same first-N test rows the
run used (N from its config.json), checks the recomputed metrics against the run's saved
test_metrics.csv, and writes per-class comparison CSVs to a new output folder.

Run from f1/:  .venv\\Scripts\\python analysis\\analyze_controlled_runs.py
"""

import csv
import hashlib
import json
import math
import sys
from pathlib import Path

import torch

F1_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(F1_DIR))

from fedids.task import MLP, evaluate, load_split, per_class_metrics, preprocessing  # noqa: E402

RUNS = {
    (21, "fedavg"): "20261026-065830_fedavg",
    (21, "quality_aware"): "20261026-065908_quality_aware",
    (42, "fedavg"): "20261026-065947_fedavg",
    (42, "quality_aware"): "20261026-070025_quality_aware",
    (123, "fedavg"): "20261026-070104_fedavg",
    (123, "quality_aware"): "20261026-070142_quality_aware",
}
EXPECTED = {"rounds": 10, "train-fraction": 0.05, "max-test-rows": 50000, "local-epochs": 1,
            "batch-size": 256, "lr": 0.001, "num-clients": 5}
OUT_DIR = F1_DIR / "analysis" / "controlled_20261026"
SEEDS = (21, 42, 123)


def fail(msg):
    sys.exit(f"STOPPED: {msg}")


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    if OUT_DIR.exists():
        fail(f"{OUT_DIR} already exists; refusing to overwrite.")

    runs, test_rows = {}, None
    for (seed, strategy), run_id in RUNS.items():
        d = F1_DIR / "runs" / run_id
        for f in ("config.json", "status.json", "test_metrics.csv", "global_model.pt"):
            if not (d / f).is_file():
                fail(f"{run_id}: missing {f}")
        cfg = json.loads((d / "config.json").read_text(encoding="utf-8"))
        status = json.loads((d / "status.json").read_text(encoding="utf-8"))
        if not status.get("completed"):
            fail(f"{run_id}: status.json does not report completion")
        if cfg.get("seed") != seed or cfg.get("strategy") != strategy:
            fail(f"{run_id}: config seed/strategy {cfg.get('seed')}/{cfg.get('strategy')} != {seed}/{strategy}")
        for k, v in EXPECTED.items():
            if cfg.get(k) != v:
                fail(f"{run_id}: config {k}={cfg.get(k)!r}, expected {v!r}")
        if test_rows not in (None, cfg["max-test-rows"]):
            fail("runs used different test subsets")
        test_rows = cfg["max-test-rows"]
        saved = {int(r["round"]): r for r in csv.DictReader(open(d / "test_metrics.csv", encoding="utf-8"))}
        if cfg["rounds"] not in saved:
            fail(f"{run_id}: no saved metrics for final round {cfg['rounds']}")
        runs[(seed, strategy)] = (run_id, d, saved[cfg["rounds"]])

    x, y = load_split("test", test_rows)
    test_hash = hashlib.sha256(x.numpy().tobytes() + y.numpy().tobytes()).hexdigest()

    verification, long_rows, per_run = [], [], {}
    for (seed, strategy), (run_id, d, saved) in runs.items():
        model = MLP()
        model.load_state_dict(torch.load(d / "global_model.pt", map_location="cpu", weights_only=True))
        ev = evaluate(model, x, y)
        checks = {m: abs(ev[m] - float(saved[m])) for m in ("accuracy", "macro_f1", "weighted_f1")}
        if int(saved["test-rows"]) != len(y) or any(v > 1e-9 for v in checks.values()):
            fail(f"{run_id}: recomputed metrics do not match saved test_metrics.csv ({checks})")
        verification.append({
            "run_id": run_id, "seed": seed, "strategy": strategy, "test_rows": len(y),
            "test_rows_sha256": test_hash,
            **{f"saved_{m}": float(saved[m]) for m in checks},
            **{f"recomputed_{m}": ev[m] for m in checks},
            "max_abs_diff": max(checks.values()),
        })
        rows = per_class_metrics(model, x, y)
        per_run[(seed, strategy)] = {r["label"]: r for r in rows}
        long_rows += [{"run_id": run_id, "seed": seed, "strategy": strategy, **r} for r in rows]

    _, encoder, _ = preprocessing()
    labels = [str(c) for c in encoder.classes_]
    support = {lab: per_run[(21, "fedavg")][lab]["support"] for lab in labels}
    n_included = sum(1 for lab in labels if support[lab] > 0)

    wide, contrib = [], []
    for lab in labels:
        row = {"label": lab, "support": support[lab], "in_macro_average": int(support[lab] > 0)}
        for s in SEEDS:
            for g in ("fedavg", "quality_aware"):
                row[f"f1_{g}_s{s}"] = per_run[(s, g)][lab]["f1"]
                row[f"pred_{g}_s{s}"] = per_run[(s, g)][lab]["predicted"]
        for g in ("fedavg", "quality_aware"):
            row[f"f1_{g}_mean"] = sum(per_run[(s, g)][lab]["f1"] for s in SEEDS) / len(SEEDS)
        row["f1_diff_mean"] = row["f1_quality_aware_mean"] - row["f1_fedavg_mean"]
        wide.append(row)
        if support[lab] > 0:
            c = {"label": lab, "support": support[lab]}
            for s in SEEDS:
                d_f1 = per_run[(s, "quality_aware")][lab]["f1"] - per_run[(s, "fedavg")][lab]["f1"]
                c[f"f1_diff_s{s}"] = d_f1
                c[f"macro_contribution_s{s}"] = d_f1 / n_included  # sums to the macro-F1 difference
            contrib.append(c)

    # Sanity: per-class contributions reproduce the recomputed macro-F1 differences.
    macro = {(v["seed"], v["strategy"]): v["recomputed_macro_f1"] for v in verification}
    for s in SEEDS:
        total = sum(c[f"macro_contribution_s{s}"] for c in contrib)
        diff = macro[(s, "quality_aware")] - macro[(s, "fedavg")]
        if not math.isclose(total, diff, abs_tol=1e-9):
            fail(f"seed {s}: contributions {total} != macro-F1 difference {diff}")

    OUT_DIR.mkdir(parents=True)
    write_csv(OUT_DIR / "verification.csv", verification)
    write_csv(OUT_DIR / "per_class_long.csv", long_rows)
    write_csv(OUT_DIR / "per_class_f1_wide.csv", wide)
    write_csv(OUT_DIR / "macro_f1_contributions.csv", contrib)
    print(f"Wrote analysis to {OUT_DIR}")


if __name__ == "__main__":
    main()
