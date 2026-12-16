"""Model, data loading and local train/evaluate helpers shared by the client and server apps."""

import json
import math
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch
from sklearn.metrics import f1_score, precision_recall_fscore_support
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

F1_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = F1_DIR / "data"
ARTIFACTS_DIR = F1_DIR.parent / "artifacts"


class MLP(nn.Module):
    """Same layout as the saved checkpoints: network.0 Linear, network.1 ReLU, network.2 Linear."""

    def __init__(self, n_in=70, n_hidden=128, n_out=15):
        super().__init__()
        self.network = nn.Sequential(nn.Linear(n_in, n_hidden), nn.ReLU(), nn.Linear(n_hidden, n_out))

    def forward(self, x):
        return self.network(x)


_PREPROCESSING = None


def preprocessing():
    """Saved StandardScaler and LabelEncoder (read-only)."""
    global _PREPROCESSING
    if _PREPROCESSING is None:
        scaler = joblib.load(ARTIFACTS_DIR / "standard_scaler.joblib")
        encoder = joblib.load(ARTIFACTS_DIR / "label_encoder.joblib")
        _PREPROCESSING = (scaler, encoder, list(scaler.feature_names_in_))
    return _PREPROCESSING


def _data_dir(data_dir):
    # None/"" -> the default f1/data (read at call time so tests can monkeypatch DATA_DIR).
    return Path(data_dir) if data_dir else DATA_DIR


def load_split(name, max_rows=None, data_dir=None):
    """Load the first `max_rows` rows of <data_dir>/<name>.csv as scaled tensors.

    Feature order comes from the scaler's feature_names_in_. Rows in the exported
    partitions are shuffled, so the head is a mixed subset (not stratified).
    """
    scaler, encoder, names = preprocessing()
    df = pd.read_csv(_data_dir(data_dir) / f"{name}.csv", nrows=max_rows or None)
    missing = [n for n in names + ["Label"] if n not in df.columns]
    if missing:
        raise ValueError(f"{name}.csv is missing column(s): {missing[:5]}")
    features = df[names].astype(np.float64)
    if not np.isfinite(features.to_numpy()).all():
        raise ValueError(f"{name}.csv contains non-finite feature values")
    # Passing named columns lets sklearn verify them against feature_names_in_.
    x = scaler.transform(features).astype(np.float32)
    y = encoder.transform(df["Label"]).astype(np.int64)
    return torch.from_numpy(x), torch.from_numpy(y)


def count_rows(name, data_dir=None):
    """Total data rows in <data_dir>/<name>.csv (excluding header)."""
    with open(_data_dir(data_dir) / f"{name}.csv", "rb") as f:
        return sum(1 for _ in f) - 1


def partition_train_rows(cid, data_dir=None):
    """Full training-partition size of client `cid` (1-based).

    Read from <data_dir>/partition_metadata.json when available, otherwise counted from the CSV.
    """
    meta_path = _data_dir(data_dir) / "partition_metadata.json"
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        for c in meta.get("client_summary", []):
            if int(c.get("client", -1)) == cid and c.get("train_rows"):
                return int(c["train_rows"])
    return count_rows(f"client_{cid}_train", data_dir)


def rows_for_fraction(total_rows, fraction):
    """Rows to use when every client takes the same fraction of its own partition.

    Keeps the clients' relative sizes (and therefore FedAvg's n_k weighting) intact.
    """
    if not 0 < fraction <= 1:
        raise ValueError(f"train fraction must be in (0, 1], got {fraction}")
    return max(1, math.ceil(total_rows * fraction))


def round_seed(base_seed, cid, server_round):
    """Distinct, reproducible local-training seed per (run seed, client, round)."""
    return int(np.random.SeedSequence([int(base_seed), int(cid), int(server_round)]).generate_state(1)[0])


BALANCING_OPTIONS = ("none", "class_weights", "smote", "smote+class_weights")


def smote_resample(x, y, seed, target=1000, k_max=5):
    """SMOTE on one client's local training rows only (never validation or test).

    Per class present locally, with n = its local row count and goal = min(target, local majority):
      * n >= goal      -> unchanged (already at or above the goal);
      * 2 <= n < goal  -> oversampled to `goal` with k_neighbors = min(k_max, n - 1), so a tiny
                          class gets a smaller k instead of an error, and does not lower k for others;
      * n == 1         -> SKIPPED: SMOTE needs at least one neighbour of the same class.
    Real rows are kept unchanged and first; synthetic rows are appended.
    Returns (x, y, info) with info = {"synthetic": int, "oversampled": {class: k}, "skipped": [class]}.
    """
    labels, counts = np.unique(y.numpy(), return_counts=True)
    goal = min(target, int(counts.max()))
    info = {"synthetic": 0, "oversampled": {}, "skipped": []}
    new_x, new_y = [], []
    for cls, n in zip(labels.tolist(), counts.tolist()):
        if n >= goal:
            continue
        if n < 2:
            info["skipped"].append(int(cls))
            continue
        from imblearn.over_sampling import SMOTE

        k = min(k_max, n - 1)
        smote = SMOTE(sampling_strategy={int(cls): goal}, k_neighbors=k, random_state=seed + int(cls))
        xr, yr = smote.fit_resample(x.numpy(), y.numpy())
        new_x.append(xr[len(x):])  # fit_resample returns the real rows first, then this class's synthetic rows
        new_y.append(yr[len(y):])
        info["oversampled"][int(cls)] = k
    if new_x:
        x = torch.cat([x, torch.from_numpy(np.concatenate(new_x).astype(np.float32))])
        y = torch.cat([y, torch.from_numpy(np.concatenate(new_y).astype(np.int64))])
        info["synthetic"] = int(sum(len(a) for a in new_y))
    return x, y, info


STEP_MATCH_OPTIONS = ("none", "smote")


def smote_synthetic_rows(y, target=1000):
    """How many rows smote_resample would add for these labels (same rules, nothing generated)."""
    _, counts = np.unique(y.numpy(), return_counts=True)
    goal = min(target, int(counts.max()))
    return int(sum(goal - n for n in counts.tolist() if 2 <= n < goal))


def smote_matched_steps(y, epochs, batch_size, target=1000):
    """Optimizer steps a SMOTE client with these labels takes: epochs * ceil((real + synthetic) / batch)."""
    return epochs * math.ceil((len(y) + smote_synthetic_rows(y, target)) / batch_size)


def local_balance(x, y, option, seed, n_classes, smote_target=1000, weight_cap=10.0):
    """Apply one balancing option to a client's local training rows.

    Returns (x, y, class_weight or None, info). info["real_rows"] is always the number of real
    rows passed in: that is what the client reports as num-examples, so synthetic rows never
    change FedAvg or quality-aware aggregation weights.
    """
    if option not in BALANCING_OPTIONS:
        raise ValueError(f"unknown balancing option {option!r}; choose from {BALANCING_OPTIONS}")
    info = {"real_rows": int(len(y)), "synthetic": 0, "oversampled": {}, "skipped": []}
    if option in ("smote", "smote+class_weights"):
        x, y, smote_info = smote_resample(x, y, seed, target=smote_target)
        info.update(smote_info)
    weight = class_weights(y, n_classes, cap=weight_cap) if option in ("class_weights", "smote+class_weights") else None
    return x, y, weight, info


def class_bitmask(classes):
    """Encode a set of class ids as one int (MetricRecord values must be numbers)."""
    return int(sum(1 << int(c) for c in classes))


def class_weights(y, n_classes, cap=10.0):
    """'Balanced' cross-entropy weights n / (classes_present * n_c), capped, from the given labels.

    Classes absent from `y` get weight 1 (they contribute no loss terms locally).
    """
    counts = np.bincount(y.numpy(), minlength=n_classes).astype(np.float64)
    present = counts > 0
    w = np.ones(n_classes)
    w[present] = counts.sum() / (present.sum() * counts[present])
    return torch.tensor(np.minimum(w, cap), dtype=torch.float32)


def train(model, x, y, epochs, lr, batch_size, seed, class_weight=None, total_steps=None):
    """Local training; returns the mean loss per row seen.

    total_steps (step-matched control): ignore `epochs` and take exactly this many optimizer steps,
    starting a new reshuffled pass over the same rows whenever one ends; the last pass may be partial.
    """
    if total_steps is not None and total_steps < 1:
        raise ValueError(f"total_steps must be at least 1, got {total_steps}")
    torch.manual_seed(seed)
    loader = DataLoader(TensorDataset(x, y), batch_size=batch_size, shuffle=True)
    optimiser = torch.optim.Adam(model.parameters(), lr=lr)
    loss_fn = nn.CrossEntropyLoss(weight=class_weight)
    model.train()
    total, seen = 0.0, 0
    if total_steps is None:
        total_steps = epochs * len(loader)
    steps = 0
    while steps < total_steps:
        for xb, yb in loader:
            optimiser.zero_grad()
            loss = loss_fn(model(xb), yb)
            loss.backward()
            optimiser.step()
            total += loss.item() * len(yb)
            seen += len(yb)
            steps += 1
            if steps == total_steps:
                break
    return total / seen


@torch.no_grad()
def evaluate(model, x, y):
    """Loss, accuracy, macro-F1 and weighted-F1 on (x, y).

    F1 scores are averaged over a fixed label set: the classes present in `y` (the true
    labels of this evaluation set). Without `labels=`, sklearn would use the union of true
    and predicted classes, so two models scored on identical rows could be averaged over
    different class sets.
    """
    model.eval()
    logits = model(x)
    loss = nn.functional.cross_entropy(logits, y).item()
    pred = logits.argmax(dim=1).numpy()
    true = y.numpy()
    labels = np.unique(true)
    return {
        "loss": loss,
        "accuracy": float((pred == true).mean()),
        "macro_f1": float(f1_score(true, pred, labels=labels, average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(true, pred, labels=labels, average="weighted", zero_division=0)),
        "f1_label_count": int(len(labels)),
    }


@torch.no_grad()
def per_class_metrics(model, x, y):
    """Precision, recall, F1 and support for every encoder class on (x, y).

    `in_macro_average` marks the classes present in `y`, i.e. the label set that
    `evaluate()` averages macro-F1 over; absent classes have support 0 and score 0.
    """
    _, encoder, _ = preprocessing()
    model.eval()
    pred = model(x).argmax(dim=1).numpy()
    true = y.numpy()
    labels = np.arange(len(encoder.classes_))
    precision, recall, f1, support = precision_recall_fscore_support(
        true, pred, labels=labels, zero_division=0
    )
    predicted = np.bincount(pred, minlength=len(labels))
    return [
        {
            "label": str(encoder.classes_[i]),
            "support": int(support[i]),
            "predicted": int(predicted[i]),
            "precision": float(precision[i]),
            "recall": float(recall[i]),
            "f1": float(f1[i]),
            "in_macro_average": int(support[i] > 0),
        }
        for i in labels
    ]
