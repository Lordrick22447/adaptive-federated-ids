"""Model, data loading and local train/evaluate helpers shared by the client and server apps."""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import torch
from sklearn.metrics import f1_score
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
    model.eval()
    logits = model(x)
    loss = nn.functional.cross_entropy(logits, y).item()
    pred = logits.argmax(dim=1).numpy()
    true = y.numpy()
    return {
        "loss": loss,
        "accuracy": float((pred == true).mean()),
        "macro_f1": float(f1_score(true, pred, average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(true, pred, average="weighted", zero_division=0)),
    }
