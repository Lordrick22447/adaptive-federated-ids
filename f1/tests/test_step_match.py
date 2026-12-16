import math
import sys
from pathlib import Path

import numpy as np
import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import make_partitions as mp  # noqa: E402
import run_fedavg  # noqa: E402
from fedids import task  # noqa: E402


def local_data(counts, seed=0):
    rng = np.random.default_rng(seed)
    y = np.concatenate([[c] * n for c, n in counts.items()])
    x = rng.normal(size=(len(y), 70)).astype(np.float32)
    return torch.from_numpy(x), torch.from_numpy(y.astype(np.int64))


@pytest.fixture
def step_sizes(monkeypatch):
    """Batch size of every optimizer step taken during the test."""
    sizes = []
    real = torch.optim.Adam.step
    forward = task.MLP.forward
    last = {}

    def counting_forward(self, x):
        last["n"] = len(x)
        return forward(self, x)

    def counting_step(self, *a, **k):
        sizes.append(last["n"])
        return real(self, *a, **k)

    monkeypatch.setattr(task.MLP, "forward", counting_forward)
    monkeypatch.setattr(torch.optim.Adam, "step", counting_step)
    return sizes


@pytest.mark.parametrize("counts", [
    {0: 3000, 1: 40, 2: 3},        # ordinary minority classes
    {0: 2000, 1: 2, 2: 40, 3: 1},  # pair (k=1) and a singleton SMOTE skips
    {0: 300, 1: 10},               # goal limited by the local majority
    {0: 500, 1: 500},              # nothing to add
    {0: 100},                      # one class only
])
def test_predicted_synthetic_rows_equal_what_smote_really_adds(counts):
    x, y = local_data(counts)
    _, yr, info = task.smote_resample(x, y, seed=3, target=1000)
    assert task.smote_synthetic_rows(y, 1000) == info["synthetic"] == len(yr) - len(y)


def test_control_takes_exactly_as_many_steps_as_smote(step_sizes):
    x, y = local_data({0: 1500, 1: 40, 2: 3})
    xs, ys, _ = task.smote_resample(x, y, seed=3, target=1000)
    task.train(task.MLP(), xs, ys, epochs=1, lr=1e-3, batch_size=256, seed=0)
    smote_steps = len(step_sizes)
    step_sizes.clear()
    matched = task.smote_matched_steps(y, epochs=1, batch_size=256, target=1000)
    task.train(task.MLP(), x, y, epochs=1, lr=1e-3, batch_size=256, seed=0, total_steps=matched)
    assert len(step_sizes) == matched == smote_steps == math.ceil(len(ys) / 256)
    assert smote_steps > math.ceil(len(y) / 256)


def test_default_training_is_unchanged_by_explicit_equal_steps():
    x, y = local_data({0: 500, 1: 80})
    weights = []
    for steps in (None, 2 * math.ceil(580 / 64)):
        torch.manual_seed(0)
        model = task.MLP()
        task.train(model, x, y, epochs=2, lr=1e-3, batch_size=64, seed=9, total_steps=steps)
        weights.append(model.state_dict())
    assert all(torch.equal(weights[0][k], weights[1][k]) for k in weights[0])


def test_zero_steps_is_rejected():
    x, y = local_data({0: 10})
    with pytest.raises(ValueError):
        task.train(task.MLP(), x, y, epochs=1, lr=1e-3, batch_size=4, seed=0, total_steps=0)


def test_step_match_cannot_be_combined_with_balancing(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "argv", ["run_fedavg.py", "--step-match", "smote", "--balancing", "smote",
                                      "--runs-dir", str(tmp_path)])
    with pytest.raises(SystemExit):
        run_fedavg.main()
    assert not list(tmp_path.iterdir())


def test_partition_seed_option_keeps_seed_as_an_alias():
    base = ["--keep-f1-test", "--out", "x"]
    assert mp.parse_args(base).seed == 42
    assert mp.parse_args(base + ["--partition-seed", "7"]).seed == 7
    assert mp.parse_args(base + ["--seed", "7"]).seed == 7
