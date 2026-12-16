"""Summarise the heterogeneity sweep and balancing ablation from saved run folders (no training).

Groups (each FedAvg and quality-aware, seeds 21, 42, 123, 10 rounds, 5% train fraction, first
50,000 rows of f1/data/test.csv):
  reference  alpha 0.5, f1/data, no balancing, ordered aggregation   runs/reference_a0.5/
  sweep      alpha 0.1, 1.0, 10 (partitions/shuffled/alpha_*), no balancing  runs/sweep_v2/alpha_*/
  ablation   alpha 0.5, f1/data, class_weights / smote / both       runs/ablation/<option>/
  step_matched_control  alpha 0.5, f1/data, no balancing, but each client takes as many optimizer
             steps as in the SMOTE runs                         runs/step_matched_a0.5/
  sweep_partition_seeds  alpha 0.1, 0.5, 10 x partition seeds 101, 202, 303 (partitions/multiseed/),
             no balancing, one row per partition                runs/sweep_pseeds/alpha_*/pseed_*/
  sweep_partition_seeds_pooled  the same runs, one row per alpha: mean of the 3 partition means.
Also listed for context: the original controlled runs (2026-10-26, unordered aggregation), the
centralised baseline (runs/centralised/), and the INVALID first sweep (runs/sweep/, partitions
written unshuffled so each client's first-5% training sample was skewed) for the record only.

Every group must contain exactly seeds 21, 42, 123 with the expected settings; otherwise the
script stops instead of summarising partial or mismatched data.

The std_over column says what each row's *_std measures: training seeds (3 runs) or, for pooled rows,
the 3 partition means. Pooled rows also give macro_f1_within_partition_std, the root mean square of the
three training-seed stds. The 9 runs behind a pooled row are not 9 independent results.

Writes analysis/step4_20261216/summary.csv (mean and sample std) and paired_differences.csv
(quality-aware minus FedAvg for the same partition and training seed). With --update, an existing
summary.csv may only gain rows and columns: the script stops if any existing value would change. Rare classes are
those present in the test subset with fewer than RARE_SUPPORT rows; classes absent from the test
subset have no F1 and are reported as absent.

Run from f1/:  .venv\\Scripts\\python analysis\\summarize_step4.py --update
"""

import csv
import json
import math
import statistics
import sys
from pathlib import Path

F1_DIR = Path(__file__).resolve().parent.parent
RUNS = F1_DIR / "runs"
OUT_DIR = F1_DIR / "analysis" / "step4_20261216"
SEEDS = [21, 42, 123]
STRATEGIES = ["fedavg", "quality_aware"]
PARTITION_SEEDS = [101, 202, 303]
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
        "clients": clients,
        "smote_skipped": sorted({n for c in clients for n in (c.get("smote-skipped-classes") or "").split(";") if n}),
    }


def check_group(name, runs, alpha=None, balancing="none", strategy=None,
                partition_seed=None, step_match="none"):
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
        if cfg.get("step-match", "none") != step_match:
            fail(f"{name}/{r['id']}: step-match {cfg.get('step-match')!r}, expected {step_match!r}")
        if partition_seed is not None:
            folder = Path(cfg["data-dir"])
            want = F1_DIR / "partitions" / "multiseed" / folder.parent.name / f"pseed_{partition_seed}"
            if cfg.get("partition-seed") != partition_seed or folder != want:
                fail(f"{name}/{r['id']}: wrong partition {cfg.get('partition-seed')} ({folder})")
        if alpha is not None and cfg.get("dirichlet-alpha", 0.5) != alpha:
            fail(f"{name}/{r['id']}: alpha {cfg.get('dirichlet-alpha')}, expected {alpha}")


def group_dir_runs(folder, strategy):
    if not folder.is_dir():
        fail(f"missing folder {folder.relative_to(F1_DIR)}")
    runs = [load_run(d) for d in sorted(folder.iterdir()) if d.is_dir() and (d / "status.json").is_file()]
    runs = [r for r in runs if r["cfg"].get("strategy") == strategy]
    return runs


def client_steps(run):
    """{(round, client): optimizer steps}, from the log or (older runs) from the logged row counts."""
    out = {}
    for c in run["clients"]:
        rows = int(c["num-examples"]) + int(float(c.get("synthetic-rows") or 0))
        steps = int(c["local-steps"]) if c.get("local-steps") else math.ceil(rows / run["cfg"]["batch-size"])
        out[int(c["round"]), int(c["client-id"])] = steps
    return out


def ms(values):
    vals = [v for v in values if v is not None]
    if len(vals) != len(values):
        return None, None
    return statistics.mean(vals), (statistics.stdev(vals) if len(vals) > 1 else None)


def pooled_row(rows):
    """One row per alpha and strategy from its per-partition rows: mean and std of the partition means."""
    out = {"experiment": "sweep_partition_seeds_pooled", "alpha": rows[0]["alpha"], "balancing": "none",
           "strategy": rows[0]["strategy"], "n_runs": sum(r["n_runs"] for r in rows), "seeds": rows[0]["seeds"]}
    for key in rows[0]:
        if key.endswith("_mean"):
            out[key], out[key[:-5] + "_std"] = ms([r[key] for r in rows])
        elif key.endswith("_never_predicted_runs"):
            out[key] = sum(r[key] for r in rows)
    out["partition_seed"] = " ".join(str(p) for p in PARTITION_SEEDS)
    out["std_over"] = "partition means"
    out["macro_f1_within_partition_std"] = math.sqrt(statistics.mean(r["macro_f1_std"] ** 2 for r in rows))
    out["macro_f1_per_partition"] = " ".join(str(r["macro_f1_mean"]) for r in rows)
    out["run_folders"] = " ".join(r["run_folders"] for r in rows)
    return out


def check_only_adds(old_path, rows):
    """Stop unless every row of the existing summary reappears with identical values."""
    old = read_csv(old_path)
    new = {(str(r["experiment"]), str(r["alpha"]), r["balancing"], r["strategy"], str(r["partition_seed"])): r
           for r in rows}
    for o in old:
        key = (o["experiment"], o["alpha"], o["balancing"], o["strategy"], o.get("partition_seed") or "")
        n = new.get(key) or fail(f"--update would drop existing row {key}")
        for col, val in o.items():
            got = n.get(col)
            if ("" if got is None else str(got)) != val:
                fail(f"--update would change {key} {col}: {val!r} -> {got!r}")


def main():
    update = "--update" in sys.argv[1:]
    if OUT_DIR.exists() and not update:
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

    smote = {(r["cfg"]["strategy"], r["cfg"]["seed"]): client_steps(r)
             for e, _, b, _, runs in groups if b == "smote" for r in runs}
    for s in STRATEGIES:
        runs = group_dir_runs(RUNS / "step_matched_a0.5", s)
        check_group(f"step-matched control/{s}", runs, strategy=s, step_match="smote")
        for r in runs:
            if client_steps(r) != smote[s, r["cfg"]["seed"]]:
                fail(f"step-matched control/{r['id']}: steps differ from the SMOTE run")
        groups.append(("step_matched_control", 0.5, "none", s, runs))
    partition_of = {}
    for a in ("0.1", "0.5", "10"):
        for s in STRATEGIES:
            for p in PARTITION_SEEDS:
                runs = group_dir_runs(RUNS / "sweep_pseeds" / f"alpha_{a}" / f"pseed_{p}", s)
                check_group(f"partition sweep alpha {a} pseed {p}/{s}", runs, alpha=float(a), strategy=s,
                            partition_seed=p)
                partition_of[len(groups)] = p
                groups.append(("sweep_partition_seeds", float(a), "none", s, runs))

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

    rows, pairs = [], {}
    for i, (experiment, alpha, balancing, strategy, runs) in enumerate(groups):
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
        row["partition_seed"] = partition_of.get(i, "")
        row["std_over"] = "training seeds"
        row["steps_per_round_all_clients"] = " ".join(
            str(sum(n for (rnd, _), n in client_steps(r).items() if rnd == 1)) if r["clients"] else "" for r in runs).strip()
        rows.append(row)
        if strategy in STRATEGIES and not experiment.startswith(("INVALID", "original")):
            for r in runs:
                key = (experiment, alpha, balancing, row["partition_seed"], r["cfg"]["seed"])
                pairs.setdefault(key, {})[strategy] = r["final"]
        if experiment == "sweep_partition_seeds" and partition_of[i] == PARTITION_SEEDS[-1]:
            rows.append(pooled_row(rows[-len(PARTITION_SEEDS):]))

    if update and (OUT_DIR / "summary.csv").is_file():
        check_only_adds(OUT_DIR / "summary.csv", rows)
    OUT_DIR.mkdir(parents=True, exist_ok=update)
    with open(OUT_DIR / "paired_differences.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["experiment", "alpha", "balancing", "partition_seed", "training_seed"]
                   + [f"{m}_{c}" for m in ("macro_f1", "accuracy") for c in (*STRATEGIES, "difference")])
        for key, final in pairs.items():
            vals = []
            for m in ("macro_f1", "accuracy"):
                fa, qa = (float(final[s][m]) for s in STRATEGIES)
                vals += [fa, qa, qa - fa]
            w.writerow([*key, *vals])
    with open(OUT_DIR / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)
    (OUT_DIR / "classes.json").write_text(json.dumps(
        {"test_rows": 50000, "rare_support_threshold": RARE_SUPPORT,
         "rare_classes": {lab: supports[lab] for lab in rare}, "absent_from_test_subset": absent},
        indent=2), encoding="utf-8")
    print(f"Wrote {OUT_DIR / 'summary.csv'} ({len(rows)} groups); rare: {rare}; absent: {absent}")


if __name__ == "__main__":
    main()
