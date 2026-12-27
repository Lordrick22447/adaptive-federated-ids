"""Final controlled results (f1/analysis/step4_*), read from the saved CSV files.

Nothing is computed from memory: every number comes from summary.csv, paired_differences.csv and
classes.json written by f1/analysis/summarize_step4.py. No torch needed.
"""

import csv
import json
import os
from pathlib import Path

ANALYSIS_ROOT = Path(os.environ.get("FINDINGS_ROOT", Path(__file__).resolve().parent.parent / "f1" / "analysis"))

BALANCING_ORDER = [
    ("none", "reference", "No balancing"),
    ("class_weights", "ablation", "Class weights"),
    ("none", "step_matched_control", "Same extra training, no new rows"),
    ("smote", "ablation", "SMOTE (extra practice examples)"),
    ("smote+class_weights", "ablation", "SMOTE + class weights"),
]
RARE_CLASSES = [("Bot", "f1_Bot"), ("Web Attack - XSS", "f1_Web_Attack__XSS"),
                ("Web Attack - Brute Force", "f1_Web_Attack__Brute_Force")]


class FindingsUnavailable(Exception):
    pass


def _latest_dir():
    dirs = sorted(d for d in ANALYSIS_ROOT.glob("step4_*") if (d / "summary.csv").is_file()) if ANALYSIS_ROOT.is_dir() else []
    if not dirs:
        raise FindingsUnavailable(f"No step4_* analysis folder with summary.csv under {ANALYSIS_ROOT.name}.")
    return dirs[-1]


def _f(v):
    try:
        return float(v) if v not in (None, "") else None
    except ValueError:
        return None


def _read(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _site_comparison():
    """Global model against each site alone over seeds (f1/analysis/summarize_log_check.py), or None."""
    path = ANALYSIS_ROOT / "log_check_seeds" / "summary.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def load():
    d = _latest_dir()
    rows = _read(d / "summary.csv")

    def pick(experiment, alpha, balancing, strategy, partition_seed=""):
        for r in rows:
            if (r["experiment"] == experiment and r["alpha"] == alpha and r["balancing"] == balancing
                    and r["strategy"] == strategy and (r.get("partition_seed") or "") == partition_seed):
                return r
        return None

    def cell(r):
        return None if r is None else {"mean": _f(r["macro_f1_mean"]), "std": _f(r["macro_f1_std"]),
                                      "accuracy": _f(r["accuracy_mean"]), "runs": int(r["n_runs"])}

    balancing = []
    for bal, exp, label in BALANCING_ORDER:
        balancing.append({"label": label, "balancing": bal, "experiment": exp,
                          "fedavg": cell(pick(exp, "0.5", bal, "fedavg")),
                          "qualityAware": cell(pick(exp, "0.5", bal, "quality_aware"))})

    cent = next((r for r in rows if r["experiment"] == "centralised_baseline"), None)

    heterogeneity = []
    for alpha in ("0.1", "0.5", "10.0"):
        parts = {}
        for strat in ("fedavg", "quality_aware"):
            parts[strat] = [
                {"partitionSeed": r["partition_seed"], "mean": _f(r["macro_f1_mean"])}
                for r in rows if r["experiment"] == "sweep_partition_seeds" and r["alpha"] == alpha
                and r["strategy"] == strat]
        pooled = {s: cell(next((r for r in rows if r["experiment"] == "sweep_partition_seeds_pooled"
                                and r["alpha"] == alpha and r["strategy"] == s), None))
                  for s in ("fedavg", "quality_aware")}
        heterogeneity.append({"alpha": float(alpha), "fedavg": parts["fedavg"], "qualityAware": parts["quality_aware"],
                              "pooled": pooled})

    paired = [r for r in _read(d / "paired_differences.csv") if r["experiment"] == "sweep_partition_seeds"]
    diffs = [_f(r["macro_f1_difference"]) for r in paired if _f(r["macro_f1_difference"]) is not None]
    quality_vs_fedavg = {
        "pairs": len(diffs),
        "meanDifference": sum(diffs) / len(diffs) if diffs else None,
        "qualityHigherIn": sum(1 for x in diffs if x > 0),
    }

    classes = json.loads((d / "classes.json").read_text(encoding="utf-8"))
    support = classes.get("rare_classes", {})
    smote = pick("ablation", "0.5", "smote", "fedavg")
    plain = pick("reference", "0.5", "none", "fedavg")
    rare = []
    for name, col in RARE_CLASSES:
        rare.append({"class": name, "testRows": support.get(name),
                     "f1NoBalancing": _f(plain[col + "_mean"]) if plain else None,
                     "f1Smote": _f(smote[col + "_mean"]) if smote else None})

    return {
        "source": f"f1/analysis/{d.name}",
        "testRows": classes.get("test_rows"),
        "absentClasses": classes.get("absent_from_test_subset", []),
        "centralised": None if cent is None else {"mean": _f(cent["macro_f1_mean"]), "std": _f(cent["macro_f1_std"]),
                                                   "accuracy": _f(cent["accuracy_mean"])},
        "balancing": balancing,
        "heterogeneity": heterogeneity,
        "qualityVsFedavg": quality_vs_fedavg,
        "rareClasses": rare,
        "siteComparison": _site_comparison(),
    }
