"""Build non-IID client partitions (class-wise Dirichlet) and a train-only StandardScaler.

Reproduces the method recorded in f1/data/partition_metadata.json. With --source-from-f1-data,
--alpha 0.5 and --seed 42 it reproduces f1/data's per-client, per-class row counts exactly
(checked with --counts-only). It cannot reproduce which individual rows went where, because
the original cleaned source file (and its row order) is not in this repo.

Procedure, in order:
  1. Pool: the cleaned CICIDS2017 rows (70 features + Label; rows with NaN/inf removed).
  2. Test split: stratified, sklearn train_test_split(test_size, stratify=Label, random_state=seed).
  3. Clients: rng = numpy.random.default_rng(seed). For each class in sorted label order, shuffle
     that class's training rows, draw shares ~ Dirichlet(alpha * ones(clients)) and counts
     ~ Multinomial(n_class, shares).
  4. Client validation: train_test_split(client rows, test_size=val_fraction, random_state=seed)
     (not stratified; size = ceil(val_fraction * client rows)).
  5. Scaler: StandardScaler fitted on the client TRAIN splits only (no validation or test rows).
  6. Row order: every written file is shuffled (numpy default_rng([seed, 1])), so taking the first
     n rows of a file (as run_fedavg.py --train-fraction does) is a representative sample.

Outputs (raw, unscaled features, same column order as f1/data) go to a NEW folder:
  client_{i}_train.csv, client_{i}_val.csv, test.csv, standard_scaler.joblib,
  label_encoder.joblib, partition_metadata.json

With --keep-f1-test (for heterogeneity sweeps), only f1/data's client train+validation rows are
re-partitioned (steps 3-5) and f1/data/test.csv is copied unchanged, so every alpha is evaluated on
exactly the same test rows as the existing runs (example: --keep-f1-test --alpha 0.1 --out ...).
Use several --partition-seed values per alpha to separate the effect of alpha from one lucky draw.

Examples (from f1/):
  .venv\\Scripts\\python make_partitions.py --source-from-f1-data --counts-only --out partitions_check
  .venv\\Scripts\\python make_partitions.py --source-from-f1-data --alpha 0.1 --out partitions_alpha0.1
  .venv\\Scripts\\python make_partitions.py --source path\\to\\MachineLearningCSV --out partitions_raw
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler

F1_DIR = Path(__file__).resolve().parent
DATA_DIR = F1_DIR / "data"
FEATURES_FROM = F1_DIR.parent / "artifacts" / "standard_scaler.joblib"  # used for the column list only
LABEL = "Label"


def feature_names():
    """The 70 model features, in training order (read from the saved scaler's feature_names_in_)."""
    return [str(n) for n in joblib.load(FEATURES_FROM).feature_names_in_]


def clean_raw(df, names):
    """Raw CICIDS2017 CSVs: strip header spaces, keep the 70 features, drop NaN/inf rows."""
    df = df.rename(columns=lambda c: c.strip())
    missing = [c for c in names + [LABEL] if c not in df.columns]
    if missing:
        raise ValueError(f"source is missing column(s): {missing[:5]}")
    df = df[names + [LABEL]].copy()
    # Some exports encode the en dash in "Web Attack – Brute Force" differently.
    df[LABEL] = df[LABEL].astype(str).str.replace(r"Web Attack \W+ ", "Web Attack - ", regex=True).str.strip()
    feats = df[names].apply(pd.to_numeric, errors="coerce")
    keep = np.isfinite(feats.to_numpy(dtype=np.float64)).all(axis=1)
    return df[keep].reset_index(drop=True)


def load_pool(args, names, labels_only=False):
    cols = [LABEL] if labels_only else names + [LABEL]
    if args.source_from_f1_data or args.keep_f1_test:
        files = [DATA_DIR / f"client_{i}_{s}.csv" for i in range(1, 6) for s in ("train", "val")]
        if not args.keep_f1_test:
            files.append(DATA_DIR / "test.csv")
        return pd.concat([pd.read_csv(f, usecols=cols)[cols] for f in files], ignore_index=True)
    src = Path(args.source)
    files = sorted(src.glob("*.csv")) if src.is_dir() else [src]
    if not files:
        raise ValueError(f"no CSV files found at {src}")
    pool = clean_raw(pd.concat([pd.read_csv(f, low_memory=False) for f in files], ignore_index=True), names)
    return pool[cols]


def partition(labels, alpha, seed, clients, test_size, val_fraction):
    """Row indices for the test split and each client's train/val split (deterministic)."""
    idx = np.arange(len(labels))
    if test_size:
        train_idx, test_idx = train_test_split(idx, test_size=test_size, stratify=labels, random_state=seed)
        train_idx = np.sort(train_idx)
    else:  # test set provided separately (--keep-f1-test)
        train_idx, test_idx = idx, np.array([], dtype=np.int64)

    rng = np.random.default_rng(seed)
    train_labels = labels[train_idx]
    client_rows = [[] for _ in range(clients)]
    for cls in sorted(np.unique(labels)):
        rows = train_idx[train_labels == cls]
        rng.shuffle(rows)
        shares = rng.dirichlet(np.full(clients, alpha))
        counts = rng.multinomial(len(rows), shares)
        for c, part in enumerate(np.split(rows, np.cumsum(counts)[:-1])):
            client_rows[c].extend(part.tolist())

    splits = []
    for rows in client_rows:
        rows = np.array(sorted(rows), dtype=np.int64)
        if len(rows) < 2:
            raise ValueError("a client received fewer than 2 rows; use a larger alpha or more data")
        tr, va = train_test_split(rows, test_size=val_fraction, random_state=seed)
        splits.append((tr, va))
    # Shuffle every output file's row order. The runner trains on the FIRST n rows of each file
    # (e.g. 5%), which is only a fair sample if rows are not grouped by source file or class.
    # Order only: the rows in each split (and every count) are unchanged.
    shuffle = np.random.default_rng([seed, 1])
    splits = [(shuffle.permutation(tr), shuffle.permutation(va)) for tr, va in splits]
    return shuffle.permutation(test_idx), splits


def class_counts(labels):
    vals, counts = np.unique(labels, return_counts=True)
    return {str(v): int(n) for v, n in zip(vals, counts)}


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--source", help="cleaned or raw CICIDS2017 CSV file, or a folder of CSVs")
    src.add_argument("--source-from-f1-data", action="store_true",
                     help="use the union of f1/data files as the row pool (same rows, different order)")
    src.add_argument("--keep-f1-test", action="store_true",
                     help="re-partition only f1/data client train+val rows; copy f1/data/test.csv unchanged")
    p.add_argument("--out", required=True, type=Path, help="new output folder (must not exist)")
    p.add_argument("--alpha", type=float, default=0.5, help="Dirichlet concentration (smaller = more skewed)")
    p.add_argument("--partition-seed", "--seed", dest="seed", type=int, default=42,
                   help="seed for this partition draw: client shares, which rows go where, the client "
                        "train/val split and row order. Independent of run_fedavg.py --seed (training)")
    p.add_argument("--clients", type=int, default=5)
    p.add_argument("--test-size", type=float, default=0.2)
    p.add_argument("--val-fraction", type=float, default=0.2)
    p.add_argument("--counts-only", action="store_true",
                   help="read labels only and write partition_metadata.json (no CSVs, no scaler)")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    out = args.out.resolve()
    if out == DATA_DIR.resolve() or DATA_DIR.resolve() in out.parents:
        sys.exit("Refusing to write into f1/data; choose another --out folder.")
    if out.exists():
        sys.exit(f"{out} already exists; refusing to overwrite.")
    if args.alpha <= 0:
        sys.exit("--alpha must be > 0")

    names = feature_names()
    pool = load_pool(args, names, labels_only=args.counts_only)
    labels = pool[LABEL].to_numpy()
    test_size = 0 if args.keep_f1_test else args.test_size
    test_idx, splits = partition(labels, args.alpha, args.seed, args.clients, test_size, args.val_fraction)
    if args.keep_f1_test:
        test_labels = pd.read_csv(DATA_DIR / "test.csv", usecols=[LABEL])[LABEL].to_numpy()
    else:
        test_labels = labels[test_idx]

    meta = {
        "seed": args.seed,
        "dirichlet_alpha": args.alpha,
        "clients": args.clients,
        "test_size": int(len(test_labels)),
        "test_source": "copy of f1/data/test.csv" if args.keep_f1_test else "stratified split of the pool",
        "partition_method": "class-wise Dirichlet allocation",
        "client_validation_fraction": args.val_fraction,
        "procedure": "stratified test split (sklearn, random_state=seed); per class in sorted order: "
                     "rng.shuffle, rng.dirichlet(alpha), rng.multinomial with rng=numpy default_rng(seed); "
                     "client validation via sklearn train_test_split(random_state=seed)",
        "source": ("f1/data client train+val files" if args.keep_f1_test
                   else "union of f1/data files" if args.source_from_f1_data else str(args.source)),
        "pool_rows": int(len(labels)),
        "counts_only": args.counts_only,
        "test_class_counts": class_counts(test_labels),
        "client_summary": [
            {
                "client": c + 1,
                "total_rows": int(len(tr) + len(va)),
                "train_rows": int(len(tr)),
                "validation_rows": int(len(va)),
                "classes_present": int(len(np.unique(labels[np.concatenate([tr, va])]))),
                "train_class_counts": class_counts(labels[tr]),
                "validation_class_counts": class_counts(labels[va]),
            }
            for c, (tr, va) in enumerate(splits)
        ],
    }

    out.mkdir(parents=True)
    if not args.counts_only:
        def write(name, rows):
            pool.iloc[rows].to_csv(out / f"{name}.csv", index=False)

        for c, (tr, va) in enumerate(splits, start=1):
            write(f"client_{c}_train", tr)
            write(f"client_{c}_val", va)
        if args.keep_f1_test:
            shutil.copyfile(DATA_DIR / "test.csv", out / "test.csv")
        else:
            write("test", test_idx)

        train_rows = np.concatenate([tr for tr, _ in splits])
        scaler = StandardScaler().fit(pool.iloc[train_rows][names].astype(np.float64))
        joblib.dump(scaler, out / "standard_scaler.joblib")
        joblib.dump(LabelEncoder().fit(labels), out / "label_encoder.joblib")
        meta["scaler_fit"] = {"rows": int(scaler.n_samples_seen_), "on": "client train splits only"}

    (out / "partition_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Wrote {'counts only' if args.counts_only else 'partitions'} to {out}")


if __name__ == "__main__":
    main()
