"""Run a Flower simulation with five non-IID clients (FedAvg or quality-aware aggregation).

Examples (one-round smoke tests, small subsets):
    .venv\\Scripts\\python run_fedavg.py --rounds 1 --max-train-rows 2000 --max-eval-rows 1000 --max-test-rows 5000
    .venv\\Scripts\\python run_fedavg.py --strategy quality_aware --rounds 1 --max-train-rows 2000 --max-eval-rows 1000 --max-test-rows 5000
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from flwr.simulation import run_simulation

from fedids.client_app import app as client_app
from fedids.server_app import STRATEGIES, build_server_app
from fedids.task import BALANCING_OPTIONS, STEP_MATCH_OPTIONS

RUNS_DIR = Path(__file__).resolve().parent / "runs"


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--strategy", choices=sorted(STRATEGIES), default="fedavg",
                   help="fedavg: n_k weights; quality_aware: n_k * max(val macro-F1, 0.05)")
    p.add_argument("--rounds", type=int, default=1)
    p.add_argument("--num-clients", type=int, default=5)
    p.add_argument("--max-train-rows", type=int, default=2000, help="rows per client for local training (0 = all)")
    p.add_argument("--train-fraction", type=float, default=0.0,
                   help="fraction (0, 1] of each client's training partition; keeps client sizes "
                        "proportional and overrides --max-train-rows (0 = off)")
    p.add_argument("--max-eval-rows", type=int, default=1000, help="rows per client for local validation (0 = all)")
    p.add_argument("--max-test-rows", type=int, default=5000, help="rows of test.csv for server evaluation (0 = all)")
    p.add_argument("--local-epochs", type=int, default=1)
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--batch-size", type=int, default=256)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--cpus-per-client", type=float, default=1.0)
    p.add_argument("--data-dir", type=Path, default=None,
                   help="partition folder (client_i_train/val.csv, test.csv); default f1/data")
    p.add_argument("--balancing", choices=BALANCING_OPTIONS, default="none",
                   help="local balancing on each client's training rows only: none, class_weights "
                        "(weighted cross-entropy), smote (k_neighbors capped per class), or both")
    p.add_argument("--smote-target", type=int, default=1000,
                   help="SMOTE: oversample each minority class up to min(target, local majority count)")
    p.add_argument("--class-weight-cap", type=float, default=10.0,
                   help="class_weights: cap on each class's loss weight")
    p.add_argument("--step-match", choices=STEP_MATCH_OPTIONS, default="none",
                   help="smote: control run on real rows only, where each client takes as many optimizer "
                        "steps as --balancing smote would give it (requires --balancing none)")
    p.add_argument("--runs-dir", type=Path, default=RUNS_DIR,
                   help="parent folder for the run's output folder (default: f1/runs)")
    return p.parse_args()


def main():
    args = parse_args()
    if not 0 <= args.train_fraction <= 1:
        sys.exit("--train-fraction must be between 0 and 1")
    if args.step_match != "none" and args.balancing != "none":
        sys.exit("--step-match is a no-balancing control; use it with --balancing none")
    runs_dir = args.runs_dir
    del args.runs_dir  # not a training setting
    cfg = {k.replace("_", "-"): v for k, v in vars(args).items()}
    cfg["data-dir"] = str(args.data_dir.resolve()) if args.data_dir else ""
    if args.data_dir:
        meta = args.data_dir / "partition_metadata.json"
        if meta.is_file():
            meta = json.loads(meta.read_text(encoding="utf-8"))
            cfg["dirichlet-alpha"] = meta.get("dirichlet_alpha")
            cfg["partition-seed"] = meta.get("seed")
    if cfg["train-fraction"] > 0:
        cfg["max-train-rows"] = None  # not used: each client takes train-fraction of its partition
    cfg["f1-labels"] = "classes present in each evaluation set's true labels"
    cfg["client-seed"] = "SeedSequence(seed, client-id, server-round)"

    tag = "" if args.balancing == "none" else "_bal-" + args.balancing.replace("+", "-")
    if args.step_match != "none":
        tag += f"_steps-{args.step_match}"
    out_dir = runs_dir / f"{datetime.now():%Y%m%d-%H%M%S}_{cfg['strategy']}{tag}"
    out_dir.mkdir(parents=True, exist_ok=False)  # never reuse/overwrite a run folder
    (out_dir / "config.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    print(f"Run output: {out_dir}")

    run_simulation(
        server_app=build_server_app(cfg, out_dir),
        client_app=client_app,
        num_supernodes=cfg["num-clients"],
        backend_config={"client_resources": {"num_cpus": cfg["cpus-per-client"], "num_gpus": 0.0}},
    )

    if not (out_dir / "status.json").exists():
        print("Simulation did not complete: no status.json written.", file=sys.stderr)
        sys.exit(1)
    print(f"Completed. Results in {out_dir}")


if __name__ == "__main__":
    main()
