import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import make_partitions as mp  # noqa: E402
from fedids import task  # noqa: E402


def local_data(counts, seed=0):
    rng = np.random.default_rng(seed)
    y = np.concatenate([[c] * n for c, n in counts.items()])
    x = rng.normal(size=(len(y), 70)).astype(np.float32)
    return torch.from_numpy(x), torch.from_numpy(y.astype(np.int64))


# --- SMOTE ---------------------------------------------------------------------------------

def test_smote_raises_minority_classes_to_target_and_keeps_real_rows():
    x, y = local_data({0: 3000, 1: 40, 2: 3})
    xr, yr, info = task.smote_resample(x, y, seed=1, target=500)
    assert np.bincount(yr.numpy()).tolist() == [3000, 500, 500]
    assert info["synthetic"] == len(yr) - len(y) == (500 - 40) + (500 - 3)
    # Real rows come first, unchanged; synthetic rows are appended.
    assert torch.equal(xr[: len(x)], x) and torch.equal(yr[: len(y)], y)


def test_smote_caps_k_per_class_and_skips_singletons():
    # class 1: 2 rows -> k=1; class 2: 40 rows -> k=5 (not lowered by class 1); class 3: 1 row -> skipped
    x, y = local_data({0: 2000, 1: 2, 2: 40, 3: 1})
    _, yr, info = task.smote_resample(x, y, seed=1, target=100)
    assert np.bincount(yr.numpy()).tolist() == [2000, 100, 100, 1]
    assert info["oversampled"] == {1: 1, 2: 5}
    assert info["skipped"] == [3]


def test_smote_target_never_exceeds_local_majority_and_noop_when_balanced():
    x, y = local_data({0: 50, 1: 10})
    _, yr, _ = task.smote_resample(x, y, seed=1, target=1000)
    assert np.bincount(yr.numpy()).tolist() == [50, 50]
    x2, y2 = local_data({0: 50, 1: 60})
    xr2, _, info = task.smote_resample(x2, y2, seed=1, target=10)
    assert info["synthetic"] == 0 and torch.equal(xr2, x2)


def test_smote_is_deterministic_for_a_seed():
    x, y = local_data({0: 1000, 1: 20})
    a = task.smote_resample(x, y, seed=7, target=200)
    b = task.smote_resample(x, y, seed=7, target=200)
    assert torch.equal(a[0], b[0])


# --- the four balancing options ------------------------------------------------------------

@pytest.mark.parametrize("option", task.BALANCING_OPTIONS)
def test_every_option_reports_real_row_count_for_aggregation(option):
    x, y = local_data({0: 1500, 1: 30, 2: 1})
    xb, yb, weight, info = task.local_balance(x, y, option, seed=3, n_classes=15, smote_target=300)
    assert info["real_rows"] == len(y) == 1531  # num-examples: never includes synthetic rows
    uses_smote = "smote" in option
    uses_weights = "class_weights" in option
    assert (info["synthetic"] > 0) == uses_smote and len(yb) == len(y) + info["synthetic"]
    assert (weight is not None) == uses_weights
    if uses_smote:
        assert info["skipped"] == [2]


def test_unknown_balancing_option_is_rejected():
    x, y = local_data({0: 10, 1: 5})
    with pytest.raises(ValueError):
        task.local_balance(x, y, "oversample-everything", seed=0, n_classes=15)


def test_class_bitmask_round_trips_through_server_decoding():
    from fedids.server_app import _decode_classes
    _, encoder, _ = task.preprocessing()
    mask = task.class_bitmask([1, 8, 14])
    assert _decode_classes(mask) == [str(encoder.classes_[i]) for i in (1, 8, 14)]
    assert _decode_classes(task.class_bitmask([])) == []


# --- class-weighted loss ----------------------------------------------------------------

def test_class_weights_balanced_formula_cap_and_absent_classes():
    y = torch.tensor([0] * 90 + [1] * 9 + [2] * 1)
    w = task.class_weights(y, n_classes=5, cap=10.0)
    # n / (present * n_c): 100/(3*90), 100/(3*9), 100/(3*1)=33.3 -> capped at 10; absent classes 1.
    assert w.tolist() == pytest.approx([100 / 270, 100 / 27, 10.0, 1.0, 1.0])


def test_train_accepts_class_weights():
    x, y = local_data({0: 200, 1: 20})
    model = task.MLP(n_out=15)
    loss = task.train(model, x, y, epochs=1, lr=1e-3, batch_size=64, seed=0,
                      class_weight=task.class_weights(y, 15))
    assert np.isfinite(loss)


# --- data-dir and fixed-test partitions ----------------------------------------------------

def _write_f1_like(d, names, labels, rng):
    for name, n in [("client_1_train", 300), ("client_1_val", 60), ("client_2_train", 200),
                    ("client_2_val", 50), ("test", 120)]:
        df = pd.DataFrame(rng.normal(size=(n, len(names))), columns=names)
        df["Label"] = rng.choice(labels, size=n)
        df.to_csv(d / f"{name}.csv", index=False)


def test_load_split_reads_from_given_data_dir(tmp_path):
    _, encoder, names = task.preprocessing()
    _write_f1_like(tmp_path, names, list(encoder.classes_[:3]), np.random.default_rng(0))
    x, y = task.load_split("client_2_train", 50, tmp_path)
    assert x.shape == (50, 70) and len(y) == 50


def test_keep_f1_test_copies_test_and_repartitions_train_pool(tmp_path, monkeypatch):
    _, encoder, names = task.preprocessing()
    src = tmp_path / "f1data"
    src.mkdir()
    _write_f1_like(src, names, list(encoder.classes_[:3]), np.random.default_rng(0))
    # The pool reads client_1..client_5; give clients 3-5 small files too.
    rng = np.random.default_rng(1)
    for c in (3, 4, 5):
        for split, n in (("train", 80), ("val", 20)):
            df = pd.DataFrame(rng.normal(size=(n, len(names))), columns=names)
            df["Label"] = rng.choice(list(encoder.classes_[:3]), size=n)
            df.to_csv(src / f"client_{c}_{split}.csv", index=False)
    monkeypatch.setattr(mp, "DATA_DIR", src)
    out = tmp_path / "alpha_0.1"
    mp.main(["--keep-f1-test", "--alpha", "0.1", "--out", str(out)])

    assert (out / "test.csv").read_bytes() == (src / "test.csv").read_bytes()
    meta = json.loads((out / "partition_metadata.json").read_text())
    assert meta["test_source"] == "copy of f1/data/test.csv" and meta["test_size"] == 120
    pool_rows = 300 + 60 + 200 + 50 + 3 * (80 + 20)
    assert sum(c["total_rows"] for c in meta["client_summary"]) == pool_rows == meta["pool_rows"]
