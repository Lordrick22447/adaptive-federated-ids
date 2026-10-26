import json
import sys
from pathlib import Path

import numpy as np
import pytest
import torch
from torch import nn

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fedids import task  # noqa: E402

# Training-partition sizes from the exported partition_metadata.json.
PARTITION_SIZES = {1: 308176, 2: 422744, 3: 687349, 4: 212151, 5: 179419}


# --- 1. proportional train fraction ------------------------------------------------------

def test_fraction_preserves_client_size_ratios():
    rows = {cid: task.rows_for_fraction(n, 0.05) for cid, n in PARTITION_SIZES.items()}
    total, used = sum(PARTITION_SIZES.values()), sum(rows.values())
    for cid, n in PARTITION_SIZES.items():
        # FedAvg weight on the subset ~ weight on the full partition (ceil rounding only).
        assert rows[cid] / used == pytest.approx(n / total, abs=1e-4)
    assert len(set(rows.values())) == 5  # unlike --max-train-rows, sizes stay unequal


def test_fraction_rounds_up_and_never_zero():
    assert task.rows_for_fraction(10, 0.01) == 1
    assert task.rows_for_fraction(1000, 0.0015) == 2
    assert task.rows_for_fraction(1000, 1.0) == 1000


@pytest.mark.parametrize("bad", [0, -0.1, 1.5])
def test_fraction_rejects_out_of_range(bad):
    with pytest.raises(ValueError):
        task.rows_for_fraction(1000, bad)


def test_partition_rows_from_metadata(tmp_path, monkeypatch):
    (tmp_path / "partition_metadata.json").write_text(json.dumps(
        {"client_summary": [{"client": 1, "train_rows": 123}, {"client": 2, "train_rows": 456}]}
    ))
    monkeypatch.setattr(task, "DATA_DIR", tmp_path)
    assert task.partition_train_rows(2) == 456


def test_partition_rows_falls_back_to_counting(tmp_path, monkeypatch):
    (tmp_path / "client_3_train.csv").write_text("a,Label\n1,X\n2,Y\n3,Z\n")
    monkeypatch.setattr(task, "DATA_DIR", tmp_path)
    assert task.partition_train_rows(3) == 3


# --- 2. fixed macro-F1 label set ---------------------------------------------------------

class FixedPredictions(nn.Module):
    """Returns logits whose argmax is a given prediction vector."""

    def __init__(self, preds, n_classes=15):
        super().__init__()
        self.logits = torch.nn.functional.one_hot(torch.tensor(preds), n_classes).float()

    def forward(self, x):
        return self.logits


def test_macro_f1_label_set_does_not_depend_on_predictions():
    y = torch.tensor([0, 0, 1, 1])
    x = torch.zeros(4, 70)
    # Both models get class 0 right and class 1 wrong; B's errors go to a class absent from y.
    a = task.evaluate(FixedPredictions([0, 0, 0, 0]), x, y)
    b = task.evaluate(FixedPredictions([0, 0, 7, 7]), x, y)
    assert a["f1_label_count"] == b["f1_label_count"] == 2
    # Averaged over {0, 1} only: class 1 F1 is 0 in both cases.
    assert a["macro_f1"] == pytest.approx((2 / 3 + 0) / 2)
    assert b["macro_f1"] == pytest.approx((1.0 + 0) / 2)


def test_macro_f1_matches_manual_mean_over_true_classes():
    y = torch.tensor([0, 1, 2, 2])
    preds = [0, 2, 2, 2]
    m = task.evaluate(FixedPredictions(preds), torch.zeros(4, 70), y)
    from sklearn.metrics import f1_score
    expected = f1_score(y.numpy(), preds, labels=[0, 1, 2], average="macro", zero_division=0)
    assert m["macro_f1"] == pytest.approx(expected)


# --- 3. per-round seed -------------------------------------------------------------------

def test_round_seed_is_reproducible():
    assert task.round_seed(42, 3, 7) == task.round_seed(42, 3, 7)


def test_round_seed_distinct_across_rounds_clients_and_runs():
    seeds = {
        task.round_seed(s, c, r)
        for s in (21, 42, 123) for c in range(1, 6) for r in range(1, 51)
    }
    assert len(seeds) == 3 * 5 * 50


def _train_once(seed):
    torch.manual_seed(0)
    model = task.MLP()
    g = torch.Generator().manual_seed(1)
    x = torch.randn(512, 70, generator=g)
    y = torch.randint(0, 15, (512,), generator=g)
    task.train(model, x, y, epochs=1, lr=1e-2, batch_size=32, seed=seed)
    return torch.cat([p.detach().flatten() for p in model.parameters()])


def test_different_round_seeds_change_local_shuffle():
    same = _train_once(task.round_seed(42, 1, 1))
    assert torch.equal(same, _train_once(task.round_seed(42, 1, 1)))
    assert not torch.equal(same, _train_once(task.round_seed(42, 1, 2)))
