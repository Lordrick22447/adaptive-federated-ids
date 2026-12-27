"""Train the extra models behind the "Check a log" page. Writes a new folder under f1/runs/log_check.

1. Site models: what each site gets if it never shares. Same initial weights, training rows (5%),
   SMOTE, local steps and seeds as the saved SMOTE federated run with seed 42; only the averaging
   between rounds is left out.
2. Second checker: a federated random forest. Every site grows trees on its own real rows and only
   the trees are pooled; a flow's score is the average over sites. It shares no weights and no
   training method with the neural network it checks.

The checker's two thresholds come from the sites' validation rows. The test rows are used once, to
report. Nothing in f1/data or in existing runs is changed.

    cd f1; .venv\\Scripts\\python.exe run_log_check.py
"""

import argparse
import json
import math
import time
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import torch
from sklearn.ensemble import RandomForestClassifier

from fedids.task import (
    F1_DIR, MLP, count_rows, evaluate, load_split, local_balance, partition_train_rows, preprocessing,
    round_seed, rows_for_fraction, train,
)

SITES = range(1, 6)
BENIGN = "BENIGN"
ROUNDS, FRACTION, LR, BATCH, SMOTE_TARGET = 10, 0.05, 0.001, 256, 1000  # as in the federated run
TREES_PER_SITE = 30
VAL_FRACTION = 0.2
MISS_FALSE_RATE = 0.002  # validation benign flows scored above the "possible miss" line
DOUBT_RATE = 0.01  # validation attacks scored below the "doubtful alert" line


def train_site(cid, x, y, seed, n_classes):
    """Ten rounds of the client's own training loop, carrying on from its own weights each time."""
    torch.manual_seed(seed)
    model = MLP()
    for r in range(1, ROUNDS + 1):
        s = round_seed(seed, cid, r)
        xb, yb, weight, _ = local_balance(x, y, "smote", s, n_classes, smote_target=SMOTE_TARGET)
        train(model, xb, yb, epochs=1, lr=LR, batch_size=BATCH, seed=s, class_weight=weight,
              total_steps=math.ceil(len(yb) / BATCH))
    model.eval()
    return model


def grow_forest(x, y, seed):
    return RandomForestClassifier(TREES_PER_SITE, min_samples_leaf=2, max_depth=24, n_jobs=4,
                                  random_state=seed).fit(x.numpy(), y.numpy())


def pooled_scores(forests, x, n_classes):
    """Class probabilities averaged over sites; a class a site never saw counts as 0 for that site."""
    total = np.zeros((len(x), n_classes))
    for f in forests:
        total[:, f.classes_] += f.predict_proba(x.numpy())
    return total / len(forests)


def detection(flagged, attack):
    return {"attacks": int(attack.sum()), "attacksFlagged": int((flagged & attack).sum()),
            "benign": int((~attack).sum()), "falseAlarms": int((flagged & ~attack).sum())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--global-model", type=Path, default=F1_DIR / "runs" / "ablation" / "smote"
                    / "20261216-111851_quality_aware_bal-smote" / "global_model.pt")
    ap.add_argument("--out", type=Path, default=F1_DIR / "runs" / "log_check")
    args = ap.parse_args()
    out = args.out / datetime.now().strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)

    _, encoder, _ = preprocessing()
    classes = [str(c) for c in encoder.classes_]
    benign = classes.index(BENIGN)
    models, forests, val = {}, [], []
    for cid in SITES:
        t = time.time()
        x, y = load_split(f"client_{cid}_train", rows_for_fraction(partition_train_rows(cid), FRACTION))
        models[f"site-{cid}"] = train_site(cid, x, y, args.seed, len(classes))
        torch.save(models[f"site-{cid}"].state_dict(), out / f"site_{cid}.pt")
        forests.append(grow_forest(x, y, args.seed + cid))
        name = f"client_{cid}_val"
        val.append(load_split(name, rows_for_fraction(count_rows(name), VAL_FRACTION)))
        print(f"site {cid}: {len(y)} rows, {time.time() - t:.1f}s", flush=True)
    for f in forests:
        f.n_jobs = 1
    joblib.dump(forests, out / "checker.joblib", compress=3)

    xv, yv = torch.cat([v[0] for v in val]), torch.cat([v[1] for v in val]).numpy()
    score = 1 - pooled_scores(forests, xv, len(classes))[:, benign]
    miss_line = float(np.quantile(score[yv == benign], 1 - MISS_FALSE_RATE))
    doubt_line = min(miss_line, float(np.quantile(score[yv != benign], DOUBT_RATE)))

    xt, yt = load_split("test", 50_000)
    truth = yt.numpy()
    attack = truth != benign
    score = 1 - pooled_scores(forests, xt, len(classes))[:, benign]
    models = {"global": MLP(), **models}
    models["global"].load_state_dict(torch.load(args.global_model, map_location="cpu", weights_only=True))
    results = {}
    for key, model in models.items():
        with torch.no_grad():
            pred = model(xt).argmax(1).numpy()
        flagged = pred != benign
        extra, doubt = ~flagged & (score > miss_line), flagged & (score < doubt_line)
        results[key] = {
            **detection(flagged, attack), "macroF1": evaluate(model, xt, yt)["macro_f1"],
            "perClass": {c: [int((flagged & (truth == i)).sum()), int((truth == i).sum())]
                         for i, c in enumerate(classes) if i != benign and (truth == i).any()},
            "secondCheck": {"possibleMisses": int(extra.sum()), "realMisses": int((extra & attack).sum()),
                            "doubted": int(doubt.sum()), "doubtedFalseAlarms": int((doubt & ~attack).sum())},
        }
    report = {
        "seed": args.seed, "testRows": len(truth), "missLine": miss_line, "doubtLine": doubt_line,
        "globalModel": str(args.global_model.resolve().relative_to(F1_DIR)).replace("\\", "/"),
        "treesPerSite": TREES_PER_SITE, "models": results, "checkerAlone": detection(score > miss_line, attack),
        "settings": {"rounds": ROUNDS, "trainFraction": FRACTION, "lr": LR, "batchSize": BATCH,
                     "smoteTarget": SMOTE_TARGET, "valFraction": VAL_FRACTION,
                     "missFalseRate": MISS_FALSE_RATE, "doubtRate": DOUBT_RATE},
    }
    # Written last: the backend only uses folders that have a report.
    (out / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "models"}))
    for k, r in results.items():
        print(k, {a: b for a, b in r.items() if a != "perClass"})
    print("saved", out)


if __name__ == "__main__":
    main()
