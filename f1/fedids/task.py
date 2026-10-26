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


def load_split(name, max_rows=None):
    """Load the first `max_rows` rows of data/<name>.csv as scaled tensors.

    Feature order comes from the scaler's feature_names_in_. Rows in the exported
    partitions are shuffled, so the head is a mixed subset (not stratified).
    """
    scaler, encoder, names = preprocessing()
    df = pd.read_csv(DATA_DIR / f"{name}.csv", nrows=max_rows or None)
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


def count_rows(name):
    """Total data rows in data/<name>.csv (excluding header)."""
    with open(DATA_DIR / f"{name}.csv", "rb") as f:
        return sum(1 for _ in f) - 1


def partition_train_rows(cid):
    """Full training-partition size of client `cid` (1-based).

    Read from data/partition_metadata.json when available, otherwise counted from the CSV.
    """
    meta_path = DATA_DIR / "partition_metadata.json"
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        for c in meta.get("client_summary", []):
            if int(c.get("client", -1)) == cid and c.get("train_rows"):
                return int(c["train_rows"])
    return count_rows(f"client_{cid}_train")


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


def train(model, x, y, epochs, lr, batch_size, seed):
    torch.manual_seed(seed)
    loader = DataLoader(TensorDataset(x, y), batch_size=batch_size, shuffle=True)
    optimiser = torch.optim.Adam(model.parameters(), lr=lr)
    loss_fn = nn.CrossEntropyLoss()
    model.train()
    total, seen = 0.0, 0
    for _ in range(epochs):
        for xb, yb in loader:
            optimiser.zero_grad()
            loss = loss_fn(model(xb), yb)
            loss.backward()
            optimiser.step()
            total += loss.item() * len(yb)
            seen += len(yb)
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
