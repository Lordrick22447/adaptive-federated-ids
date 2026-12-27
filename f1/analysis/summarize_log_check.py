"""Mean and spread over seeds of the site-alone models, the global model and the second checker.

Reads every report.json made by run_log_check.py (one per seed) and writes summary.json and
summary.csv to analysis/log_check_seeds. All seeds share one partition and one 50,000-row test set,
so the spread shows training randomness only.

    cd f1; .venv\\Scripts\\python.exe analysis\\summarize_log_check.py
"""

import csv
import json
import statistics as st
from pathlib import Path

F1 = Path(__file__).resolve().parent.parent
OUT = F1 / "analysis" / "log_check_seeds"


def stats(values):
    return {"mean": st.mean(values), "std": st.stdev(values), "values": values}


def main():
    reports = {}
    for p in sorted([*F1.glob("runs/log_check/*/report.json"), *F1.glob("runs/log_check_seeds/seed_*/*/report.json")]):
        r = json.loads(p.read_text(encoding="utf-8"))
        if r["seed"] in reports:
            raise SystemExit(f"Two reports for seed {r['seed']}: {p}")
        cfg = json.loads((F1 / r["globalModel"]).with_name("config.json").read_text(encoding="utf-8"))
        if cfg["seed"] != r["seed"]:
            raise SystemExit(f"{p}: global model has seed {cfg['seed']}, sites have {r['seed']}")
        reports[r["seed"]] = {**r, "file": p.relative_to(F1).as_posix()}
    seeds = sorted(reports)
    rs = [reports[s] for s in seeds]
    caught = lambda d: d["attacksFlagged"] / d["attacks"]
    false = lambda d: d["falseAlarms"] / d["benign"]
    models = {k: {
        "macroF1": stats([r["models"][k]["macroF1"] for r in rs]),
        "caught": stats([caught(r["models"][k]) for r in rs]),
        "falseAlarms": stats([false(r["models"][k]) for r in rs]),
    } for k in rs[0]["models"]}
    sites = [k for k in models if k != "global"]
    site_mean = [st.mean(r["models"][k]["macroF1"] for k in sites) for r in rs]
    g = [r["models"]["global"] for r in rs]
    summary = {
        "seeds": seeds, "testRows": rs[0]["testRows"], "sources": [r["file"] for r in rs], "models": models,
        "siteAverageMacroF1": stats(site_mean),
        "globalMinusSite": {k: {**stats([a["macroF1"] - r["models"][k]["macroF1"] for a, r in zip(g, rs)]),
                                "globalHigherIn": sum(a["macroF1"] > r["models"][k]["macroF1"] for a, r in zip(g, rs))}
                            for k in sites},
        "checkerAlone": {"caught": stats([caught(r["checkerAlone"]) for r in rs]),
                         "falseAlarms": stats([false(r["checkerAlone"]) for r in rs])},
        "secondCheckOnGlobal": {
            "shareOfMissesFound": stats([m["secondCheck"]["realMisses"] / (m["attacks"] - m["attacksFlagged"]) for m in g]),
            "shareOfFlagsRight": stats([m["secondCheck"]["realMisses"] / m["secondCheck"]["possibleMisses"] for m in g]),
            "shareOfFalseAlarmsDoubted": stats([m["secondCheck"]["doubtedFalseAlarms"] / m["falseAlarms"] for m in g]),
        },
    }
    OUT.mkdir(exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    with open(OUT / "summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["model", "seeds", *(f"{m}_{s}" for m in ("macro_f1", "attacks_caught", "false_alarm_rate") for s in ("mean", "std"))])
        for k, m in models.items():
            w.writerow([k, len(seeds), *(f"{m[c][s]:.4f}" for c in ("macroF1", "caught", "falseAlarms") for s in ("mean", "std"))])
        c = summary["checkerAlone"]
        w.writerow(["second_checker", len(seeds), "", "", *(f"{c[k][s]:.4f}" for k in ("caught", "falseAlarms") for s in ("mean", "std"))])
    print(json.dumps({k: v for k, v in summary.items() if k != "models"}, indent=1))
    print((OUT / "summary.csv").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
