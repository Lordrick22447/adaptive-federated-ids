import json
import math
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import make_partitions as mp  # noqa: E402

NAMES = mp.feature_names()


def synthetic_labels(seed=0):
    rng = np.random.default_rng(seed)
    sizes = {"BENIGN": 4000, "DDoS": 900, "PortScan": 600, "Bot": 60, "Heartbleed": 11}
    labels = np.concatenate([[k] * n for k, n in sizes.items()])
    rng.shuffle(labels)
    return labels


def test_splits_are_disjoint_and_cover_the_pool():
    labels = synthetic_labels()
    test_idx, splits = mp.partition(labels, alpha=0.5, seed=42, clients=5, test_size=0.2, val_fraction=0.2)
    parts = [test_idx] + [p for tr, va in splits for p in (tr, va)]
    allrows = np.concatenate(parts)
    assert len(allrows) == len(set(allrows.tolist())) == len(labels)


def test_test_split_is_stratified_and_client_val_uses_ceil():
    labels = synthetic_labels()
    test_idx, splits = mp.partition(labels, alpha=0.5, seed=42, clients=5, test_size=0.2, val_fraction=0.2)
    for cls, n in mp.class_counts(labels).items():
        assert abs(mp.class_counts(labels[test_idx]).get(cls, 0) - 0.2 * n) <= 1
    for tr, va in splits:
        assert len(va) == math.ceil(0.2 * (len(tr) + len(va)))


def test_same_seed_is_deterministic_and_alpha_matters():
    labels = synthetic_labels()
    a = mp.partition(labels, 0.5, 42, 5, 0.2, 0.2)
    b = mp.partition(labels, 0.5, 42, 5, 0.2, 0.2)
    c = mp.partition(labels, 5.0, 42, 5, 0.2, 0.2)
    sizes = lambda r: [len(tr) + len(va) for tr, va in r[1]]  # noqa: E731
    assert np.array_equal(a[0], b[0]) and sizes(a) == sizes(b)
    assert sizes(a) != sizes(c)


def test_clean_raw_strips_headers_drops_non_finite_and_normalises_labels():
    raw = pd.DataFrame({f" {n}": [1.0, 2.0, np.inf, 3.0] for n in NAMES})
    raw[f" {NAMES[0]}"] = [1.0, np.nan, 2.0, 3.0]
    raw[" Label"] = ["BENIGN", "BENIGN", "BENIGN", "Web Attack \x96 Brute Force"]
    raw["Extra Column"] = 0
    out = mp.clean_raw(raw, NAMES)
    assert list(out.columns) == NAMES + ["Label"]
    assert len(out) == 2  # NaN row and inf row removed
    assert out["Label"].tolist() == ["BENIGN", "Web Attack - Brute Force"]


def _write_source(path, seed=0):
    labels = synthetic_labels(seed)
    rng = np.random.default_rng(seed)
    df = pd.DataFrame(rng.normal(size=(len(labels), len(NAMES))) * 10 + 5, columns=NAMES)
    df["Label"] = labels
    df.to_csv(path, index=False)
    return df


def test_full_run_writes_partitions_and_train_only_scaler(tmp_path):
    src = tmp_path / "source.csv"
    _write_source(src)
    out = tmp_path / "parts"
    mp.main(["--source", str(src), "--out", str(out), "--alpha", "0.3"])
    meta = json.loads((out / "partition_metadata.json").read_text())
    assert meta["dirichlet_alpha"] == 0.3

    train = pd.concat([pd.read_csv(out / f"client_{i}_train.csv") for i in range(1, 6)])
    others = pd.concat([pd.read_csv(out / f"client_{i}_val.csv") for i in range(1, 6)]
                       + [pd.read_csv(out / "test.csv")])
    assert list(train.columns) == NAMES + ["Label"]
    scaler = joblib.load(out / "standard_scaler.joblib")
    assert scaler.n_samples_seen_ == len(train) == meta["scaler_fit"]["rows"]
    # Fitted on client train rows only: equals the train-only mean, not the all-rows mean.
    assert np.allclose(scaler.mean_, train[NAMES].mean().to_numpy())
    all_mean = pd.concat([train, others])[NAMES].mean().to_numpy()
    assert not np.allclose(scaler.mean_, all_mean)
    assert list(joblib.load(out / "label_encoder.joblib").classes_) == sorted(set(train["Label"]) | set(others["Label"]))


def test_counts_only_writes_metadata_only(tmp_path):
    src = tmp_path / "source.csv"
    _write_source(src)
    out = tmp_path / "counts"
    mp.main(["--source", str(src), "--out", str(out), "--counts-only"])
    assert [p.name for p in out.iterdir()] == ["partition_metadata.json"]


def test_refuses_existing_folder_and_f1_data(tmp_path):
    src = tmp_path / "source.csv"
    _write_source(src)
    existing = tmp_path / "exists"
    existing.mkdir()
    with pytest.raises(SystemExit):
        mp.main(["--source", str(src), "--out", str(existing)])
    with pytest.raises(SystemExit):
        mp.main(["--source", str(src), "--out", str(mp.DATA_DIR / "anything")])
    assert not (mp.DATA_DIR / "anything").exists()


def test_written_files_are_shuffled_so_first_rows_are_representative(tmp_path):
    # Worst case for the old bug: a pool grouped by class, as when client files are concatenated.
    rng = np.random.default_rng(0)
    sizes = {"BENIGN": 6000, "DDoS": 3000, "PortScan": 1000}
    labels = np.concatenate([[k] * n for k, n in sizes.items()])  # grouped, not shuffled
    df = pd.DataFrame(rng.normal(size=(len(labels), len(NAMES))), columns=NAMES)
    df["Label"] = labels
    src = tmp_path / "grouped.csv"
    df.to_csv(src, index=False)
    out = tmp_path / "parts"
    mp.main(["--source", str(src), "--out", str(out), "--alpha", "100"])
    for name in ["client_1_train", "client_3_train", "test"]:
        full = pd.read_csv(out / f"{name}.csv", usecols=["Label"])["Label"]
        head = full.iloc[: max(200, len(full) // 10)]
        for cls in sizes:
            assert abs(head.eq(cls).mean() - full.eq(cls).mean()) < 0.08, (name, cls)


def test_shuffling_keeps_the_same_rows_and_counts():
    labels = synthetic_labels()
    test_idx, splits = mp.partition(labels, 0.5, 42, 5, 0.2, 0.2)
    assert not all(np.all(np.diff(tr) > 0) for tr, _ in splits)  # not in sorted pool order
    counts = [mp.class_counts(labels[np.concatenate([tr, va])]) for tr, va in splits]
    again = mp.partition(labels, 0.5, 42, 5, 0.2, 0.2)
    assert counts == [mp.class_counts(labels[np.concatenate([tr, va])]) for tr, va in again[1]]
    assert all(np.array_equal(a, b) for (a, _), (b, _) in zip(splits, again[1]))  # deterministic
