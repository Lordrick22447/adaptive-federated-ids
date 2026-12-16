"""Summarise the heterogeneity sweep and balancing ablation from saved run folders (no training).

Groups (each FedAvg and quality-aware, seeds 21, 42, 123, 10 rounds, 5% train fraction, first
50,000 rows of f1/data/test.csv):
  reference  alpha 0.5, f1/data, no balancing, ordered aggregation   runs/reference_a0.5/
  sweep      alpha 0.1, 1.0, 10 (partitions/shuffled/alpha_*), no balancing  runs/sweep_v2/alpha_*/
  ablation   alpha 0.5, f1/data, class_weights / smote / both       runs/ablation/<option>/
Also listed for context: the original controlled runs (2026-10-26, unordered aggregation), the
centralised baseline (runs/centralised/), and the INVALID first sweep (runs/sweep/, partitions
written unshuffled so each client's first-5% training sample was skewed) for the record only.

Every group must contain exactly seeds 21, 42, 123 with the expected settings; otherwise the
script stops instead of summarising partial or mismatched data.

Writes analysis/step4_20261216/summary.csv (mean and sample std across seeds). Rare classes are
those present in the test subset with fewer than RARE_SUPPORT rows; classes absent from the test
subset have no F1 and are reported as absent.

Run from f1/:  .venv\\Scripts\\python analysis\\summarize_step4.py
"""

import csv
import json
import statistics
import sys
from pathlib import Path

F1_DIR = Path(__file__).resolve().parent.parent
RUNS = F1_DIR / "runs"
OUT_DIR = F1_DIR / "analysis" / "step4_20261216"
SEEDS = [21, 42, 123]
STRATEGIES = ["fedavg", "quality_aware"]
RARE_SUPPORT = 1000
EXPECTED = {"rounds": 10, "train-fraction": 0.05, "max-test-rows": 50000, "local-epochs": 1,
            "lr": 0.001, "batch-size": 256, "max-eval-rows": 1000, "num-clients": 5}
ORIGINAL_CONTROLLED = {
    "fedavg": ["20261026-065830_fedavg", "20261026-065947_fedavg", "20261026-070104_fedavg"],
    "quality_aware": ["20261026-065908_quality_aware", "20261026-070025_quality_aware",
                      "20261026-070142_quality_aware"],
}


def fail(msg):
    sys.exit(f"STOPPED: {msg}")


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_run(d, round_key="round"):
    status = json.loads((d / "status.json").read_text(encoding="utf-8"))
    if not status.get("completed"):
        fail(f"{d.name}: not completed")
    cfg = json.loads((d / "config.json").read_text(encoding="utf-8"))
    final = max(read_csv(d / "test_metrics.csv"), key=lambda r: int(r[round_key]))
    if int(final["test-rows"]) != 50000:
        fail(f"{d.name}: {final['test-rows']} test rows, expected 50000")
    per_class_path = d / "test_per_class_final.csv"
    per_class = {r["label"]: r for r in read_csv(per_class_path)} if per_class_path.is_file() else None
    clients = read_csv(d / "client_train_metrics.csv") if (d / "client_train_metrics.csv").is_file() else []
    last = max((int(c["round"]) for c in clients), default=None)
    last_clients = [c for c in clients if int(c["round"]) == last]
    return {
        "id": d.name, "cfg": cfg, "final": final, "per_class": per_class,
        "real_rows": sum(int(c["num-examples"]) for c in last_clients) if last_clients else None,
        "synthetic_rows": (sum(int(float(c.get("synthetic-rows") or 0)) for c in last_clients)
                           if last_clients else None),
        "smote_skipped": sorted({n for c in clients for n in (c.get("smote-skipped-classes") or "").split(";") if n}),
    }


def check_group(name, runs, alpha=None, balancing="none", strategy=None):
    seeds = sorted(r["cfg"].get("seed") for r in runs)
    if seeds != SEEDS:
        fail(f"{name}: seeds {seeds}, expected {SEEDS}")
    for r in runs:
        cfg = r["cfg"]
        for k, v in EXPECTED.items():
            if k in cfg and cfg[k] != v:
                fail(f"{name}/{r['id']}: {k}={cfg[k]!r}, expected {v!r}")
        if strategy and cfg.get("strategy") != strategy:
            fail(f"{name}/{r['id']}: strategy {cfg.get('strategy')}")
        if cfg.get("balancing", "none") != balancing:
            fail(f"{name}/{r['id']}: balancing {cfg.get('balancing')!r}, expected {balancing!r}")
        if alpha is not None and cfg.get("dirichlet-alpha", 0.5) != alpha:
            fail(f"{name}/{r['id']}: alpha {cfg.get('dirichlet-alpha')}, expected {alpha}")


def group_dir_runs(folder, strategy):
    if not folder.is_dir():
        fail(f"missing folder {folder.relative_to(F1_DIR)}")
    runs = [load_run(d) for d in sorted(folder.iterdir()) if d.is_dir() and (d / "status.json").is_file()]
    runs = [r for r in runs if r["cfg"].get("strategy") == strategy]
    return runs


def ms(values):
    vals = [v for v in values if v is not None]
    if len(vals) != len(values):
        return None, None
    return statistics.mean(vals), (statistics.stdev(vals) if len(vals) > 1 else None)


def main():
    if OUT_DIR.exists():
        fail(f"{OUT_DIR} already exists; refusing to overwrite.")
    groups = []  # (experiment, alpha, balancing, strategy, runs, per-class source note)
    for s in STRATEGIES:
        runs = group_dir_runs(RUNS / "reference_a0.5", s)
        check_group(f"reference/{s}", runs, strategy=s)
        groups.append(("reference", 0.5, "none", s, runs))
    for a in ("0.1", "1.0", "10"):
        for s in STRATEGIES:
            runs = group_dir_runs(RUNS / "sweep_v2" / f"alpha_{a}", s)
            check_group(f"sweep alpha {a}/{s}", runs, alpha=float(a), strategy=s)
            groups.append(("sweep", float(a), "none", s, runs))
    for b in ("class_weights", "smote", "smote+class_weights"):
        for s in STRATEGIES:
            runs = group_dir_runs(RUNS / "ablation" / b.replace("+", "-"), s)
            check_group(f"ablation {b}/{s}", runs, balancing=b, strategy=s)
            groups.append(("ablation", 0.5, b, s, runs))

    # Context rows: original unordered controlled runs (per-class from the committed analysis CSV).
    long = read_csv(F1_DIR / "analysis" / "controlled_20261026" / "per_class_long.csv")
    for s in STRATEGIES:
        runs = [load_run(RUNS / rid) for rid in ORIGINAL_CONTROLLED[s]]
        check_group(f"original/{s}", runs, strategy=s)
        for r in runs:
            r["per_class"] = {row["label"]: row for row in long if row["run_id"] == r["id"]}
        groups.append(("original_controlled_unordered", 0.5, "none", s, runs))
    for a in ("0.1", "1.0", "10"):
        for s in STRATEGIES:
            runs = group_dir_runs(RUNS / "sweep" / f"alpha_{a}", s)
            check_group(f"invalid sweep alpha {a}/{s}", runs, alpha=float(a), strategy=s)
            groups.append(("INVALID_sweep_v1_unshuffled_partitions", float(a), "none", s, runs))
    cen = [load_run(d, round_key="epoch") for d in sorted((RUNS / "centralised").iterdir())
           if d.is_dir() and (d / "status.json").is_file()]
    cen = [r for r in cen if r["cfg"].get("max-test-rows") == 50000 and r["cfg"].get("train-fraction") == 0.05]
    if sorted(r["cfg"]["seed"] for r in cen) != SEEDS:
        fail("centralised baseline: expected exactly seeds 21, 42, 123")
    groups.append(("centralised_baseline", None, "none", "centralised", cen))

    supports = {lab: int(row["support"]) for lab, row in groups[0][4][0]["per_class"].items()}
    rare = [lab for lab, n in supports.items() if 0 < n < RARE_SUPPORT]
    absent = [lab for lab, n in supports.items() if n == 0]

    rows = []
    for experiment, alpha, balancing, strategy, runs in groups:
        runs = sorted(runs, key=lambda r: r["cfg"]["seed"])
        row = {
            "experiment": experiment, "alpha": alpha if alpha is not None else "", "balancing": balancing,
            "strategy": strategy, "n_runs": len(runs), "seeds": " ".join(str(r["cfg"]["seed"]) for r in runs),
        }
        for metric in ("accuracy", "macro_f1", "weighted_f1"):
            m, sd = ms([float(r["final"][metric]) for r in runs])
            row[f"{metric}_mean"], row[f"{metric}_std"] = m, sd
            row[f"{metric}_per_seed"] = " ".join(r["final"][metric] for r in runs)
        for lab in rare:
            m, sd = ms([float(r["per_class"][lab]["f1"]) if r["per_class"] else None for r in runs])
            key = "f1_" + lab.replace(" ", "_").replace("-", "")
            row[f"{key}_mean"], row[f"{key}_std"] = m, sd
            row[f"{key}_never_predicted_runs"] = sum(
                1 for r in runs if r["per_class"] and int(r["per_class"][lab]["predicted"]) == 0)
        row["real_train_rows_last_round"] = " ".join(str(r["real_rows"]) for r in runs)
        row["synthetic_rows_last_round"] = " ".join(str(r["synthetic_rows"]) for r in runs)
        row["smote_skipped_classes_any_round"] = "; ".join(sorted({c for r in runs for c in r["smote_skipped"]}))
        row["run_folders"] = " ".join(r["id"] for r in runs)
        rows.append(row)

    OUT_DIR.mkdir(parents=True)
    with open(OUT_DIR / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (OUT_DIR / "classes.json").write_text(json.dumps(
        {"test_rows": 50000, "rare_support_threshold": RARE_SUPPORT,
         "rare_classes": {lab: supports[lab] for lab in rare}, "absent_from_test_subset": absent},
        indent=2), encoding="utf-8")
    print(f"Wrote {OUT_DIR / 'summary.csv'} ({len(rows)} groups); rare: {rare}; absent: {absent}")


if __name__ == "__main__":
    main()
