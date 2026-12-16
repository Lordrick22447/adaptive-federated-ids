"""Centralised MLP baseline, matched to the Flower controlled runs.

Same as the controlled runs (run_fedavg.py --rounds 10 --train-fraction 0.05 --max-test-rows 50000):
  * training rows: exactly the rows the five clients train on (first ceil(fraction * partition)
    rows of each data/client_i_train.csv), pooled in one place instead of federated;
  * initial weights: torch.manual_seed(seed) then MLP(), as the Flower server does;
  * optimiser and schedule: Adam, lr, batch size; epochs = rounds x local epochs (10), so every
    training row is seen as many times as in the federated runs;
  * preprocessing: the saved artifacts/standard_scaler.joblib and label encoder (fedids.task);
  * evaluation: the first max-test-rows rows of data/test.csv with fedids.task.evaluate and
    per_class_metrics (F1 averaged over classes present in the test rows).
No validation-based selection: the model after the last epoch is the one reported.

Each seed writes a new folder under runs/centralised/ (never reused):
  config.json, status.json, test_metrics.csv (epoch 0 = initial model, final epoch),
  test_per_class_final.csv, model.pt

Example (from f1/):  .venv\\Scripts\\python run_centralised.py --seeds 21 42 123
"""

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

import torch

from fedids.task import (
    MLP, evaluate, load_split, partition_train_rows, per_class_metrics, rows_for_fraction, train,
)

RUNS_DIR = Path(__file__).resolve().parent / "runs" / "centralised"


def write_csv(path, rows):
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def pooled_training_rows(num_clients, fraction):
    """The rows each client trains on in the federated runs, concatenated in client order."""
    xs, ys, per_client = [], [], {}
    for cid in range(1, num_clients + 1):
        n = rows_for_fraction(partition_train_rows(cid), fraction)
        x, y = load_split(f"client_{cid}_train", n)
        xs.append(x)
        ys.append(y)
        per_client[cid] = len(y)
    return torch.cat(xs), torch.cat(ys), per_client


def run_one(seed, args, x_train, y_train, per_client, x_test, y_test):
    base = args.runs_dir / f"{datetime.now():%Y%m%d-%H%M%S}_centralised_s{seed}"
    out_dir, n = base, 1
    while out_dir.exists():  # same seed within the same second: never reuse a folder
        n += 1
        out_dir = base.with_name(f"{base.name}-{n}")
    out_dir.mkdir(parents=True, exist_ok=False)
    cfg = {
        "strategy": "centralised",
        "seed": seed,
        "epochs": args.epochs,
        "matched-to": "Flower controlled runs: rounds x local epochs = epochs",
        "train-fraction": args.train_fraction,
        "num-clients": args.num_clients,
        "train-rows": int(len(y_train)),
        "train-rows-per-client": per_client,
        "max-test-rows": args.max_test_rows,
        "lr": args.lr,
        "batch-size": args.batch_size,
        "scaler": "artifacts/standard_scaler.joblib (saved scaler, as in the Flower runs)",
        "f1-labels": "classes present in each evaluation set's true labels",
    }
    (out_dir / "config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")

    torch.manual_seed(seed)
    model = MLP()
    rows = [{"epoch": 0, "test-rows": len(y_test), **evaluate(model, x_test, y_test)}]
    train_loss = train(model, x_train, y_train, epochs=args.epochs, lr=args.lr,
                       batch_size=args.batch_size, seed=seed)
    final = evaluate(model, x_test, y_test)
    rows.append({"epoch": args.epochs, "test-rows": len(y_test), "train-loss": train_loss, **final})

    write_csv(out_dir / "test_metrics.csv", rows)
    write_csv(out_dir / "test_per_class_final.csv",
              [{"epoch": args.epochs, **r} for r in per_class_metrics(model, x_test, y_test)])
    torch.save(model.state_dict(), out_dir / "model.pt")
    (out_dir / "status.json").write_text(json.dumps({"completed": True, "epochs": args.epochs}, indent=2),
                                         encoding="utf-8")
    return out_dir, final


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--seeds", type=int, nargs="+", default=[21, 42, 123])
    p.add_argument("--epochs", type=int, default=10)
    p.add_argument("--train-fraction", type=float, default=0.05)
    p.add_argument("--num-clients", type=int, default=5)
    p.add_argument("--max-test-rows", type=int, default=50000)
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--batch-size", type=int, default=256)
    p.add_argument("--runs-dir", type=Path, default=RUNS_DIR)
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if not 0 < args.train_fraction <= 1:
        sys.exit("--train-fraction must be in (0, 1]")
    x_train, y_train, per_client = pooled_training_rows(args.num_clients, args.train_fraction)
    x_test, y_test = load_split("test", args.max_test_rows)
    for seed in args.seeds:
        out_dir, final = run_one(seed, args, x_train, y_train, per_client, x_test, y_test)
        print(f"seed {seed}: accuracy {final['accuracy']:.4f} macro-F1 {final['macro_f1']:.4f} "
              f"weighted-F1 {final['weighted_f1']:.4f} -> {out_dir}")


if __name__ == "__main__":
    main()
