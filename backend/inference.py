"""Inference with the saved PyTorch MLP, StandardScaler and LabelEncoder. No training.

Feature order is taken from the scaler's `feature_names_in_`; it is never guessed.
"""

import csv
import hashlib
import math
import warnings
from functools import lru_cache

import artifact_store as store

SCALER_FILE = "standard_scaler.joblib"
ENCODER_FILE = "label_encoder.joblib"
SAMPLES_FILE = "demo_test_samples.csv"
SAMPLES_NOTE = (
    "Demonstration rows from the cleaned dataset; not a verified independent test set. "
    "Predictions on these rows do not measure model generalisation."
)

MODELS = {
    "noniid_quality_aware": ("noniid_quality_aware_global_model.pt", "Quality-aware", "non-iid"),
    "noniid_fedavg": ("noniid_fedavg_global_model.pt", "FedAvg", "non-iid"),
    "quality_aware": ("quality_aware_global_model.pt", "Quality-aware", "initial"),
    "fedavg": ("fedavg_global_model.pt", "FedAvg", "initial"),
    "centralised": ("centralised_mlp.pt", "Centralised MLP", "centralised"),
}
DEFAULT_MODEL = "noniid_quality_aware"


class InferenceUnavailable(Exception):
    """Artifacts or libraries needed for inference could not be loaded."""


class InvalidInput(Exception):
    def __init__(self, errors):
        super().__init__("; ".join(errors))
        self.errors = errors


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@lru_cache(maxsize=1)
def load_preprocessing():
    try:
        import joblib
    except ImportError as exc:
        raise InferenceUnavailable(f"Missing dependency: {exc.name}") from exc
    for f in (SCALER_FILE, ENCODER_FILE):
        if not store.exists(f):
            raise InferenceUnavailable(f"Artifact not found: {f}")
    try:
        scaler = joblib.load(store.path(SCALER_FILE))
        encoder = joblib.load(store.path(ENCODER_FILE))
    except Exception as exc:
        raise InferenceUnavailable(f"Failed to load scaler/encoder: {exc}") from exc
    names = getattr(scaler, "feature_names_in_", None)
    if names is None:
        raise InferenceUnavailable("Scaler has no feature_names_in_; feature order cannot be verified.")
    return scaler, encoder, [str(n) for n in names]


@lru_cache(maxsize=len(MODELS))
def load_model(key):
    if key not in MODELS:
        raise KeyError(key)
    filename = MODELS[key][0]
    if not store.exists(filename):
        raise InferenceUnavailable(f"Artifact not found: {filename}")
    try:
        import torch
        from torch import nn
    except ImportError as exc:
        raise InferenceUnavailable(f"Missing dependency: {exc.name}") from exc

    _, encoder, names = load_preprocessing()

    class MLP(nn.Module):
        # Matches the saved state_dict keys: network.0 (Linear), network.1 (ReLU), network.2 (Linear).
        def __init__(self, n_in, n_hidden, n_out):
            super().__init__()
            self.network = nn.Sequential(nn.Linear(n_in, n_hidden), nn.ReLU(), nn.Linear(n_hidden, n_out))

        def forward(self, x):
            return self.network(x)

    try:
        state = torch.load(store.path(filename), map_location="cpu", weights_only=True)
        n_hidden, n_in = state["network.0.weight"].shape
        n_out = state["network.2.weight"].shape[0]
        model = MLP(n_in, n_hidden, n_out)
        model.load_state_dict(state)
    except Exception as exc:
        raise InferenceUnavailable(f"Failed to load model {filename}: {exc}") from exc
    model.eval()
    if n_in != len(names):
        raise InferenceUnavailable(f"Model expects {n_in} features but scaler has {len(names)}.")
    if n_out != len(encoder.classes_):
        raise InferenceUnavailable(f"Model has {n_out} outputs but encoder has {len(encoder.classes_)} classes.")
    return model, {"inputs": n_in, "hidden": n_hidden, "outputs": n_out}, _sha256(store.path(filename))


def validate(features, names):
    if not isinstance(features, dict):
        raise InvalidInput(["'features' must be an object mapping feature name to number."])
    errors = []
    missing = [n for n in names if n not in features]
    extra = [k for k in features if k not in names]
    if missing:
        errors.append(f"Missing {len(missing)} feature(s): {missing[:10]}{' ...' if len(missing) > 10 else ''}")
    if extra:
        errors.append(f"Unknown feature(s): {extra[:10]}{' ...' if len(extra) > 10 else ''}")
    for n in names:
        if n not in features:
            continue
        v = features[n]
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            errors.append(f"'{n}' must be a number, got {type(v).__name__}.")
        elif not math.isfinite(v):
            errors.append(f"'{n}' must be finite, got {v}.")
    if errors:
        raise InvalidInput(errors)
    return [float(features[n]) for n in names]


def predict(features, model_key=DEFAULT_MODEL, top_k=3):
    import numpy as np
    import torch

    scaler, encoder, names = load_preprocessing()
    model, shape, digest = load_model(model_key)
    row = validate(features, names)

    with warnings.catch_warnings():
        # Values are already in feature_names_in_ order; silence the "no feature names" warning.
        warnings.simplefilter("ignore", UserWarning)
        scaled = scaler.transform(np.array([row], dtype=np.float64))
    with torch.no_grad():
        probs = torch.softmax(model(torch.tensor(scaled, dtype=torch.float32)), dim=1)[0]

    order = torch.argsort(probs, descending=True)[:top_k].tolist()
    filename, method, setting = MODELS[model_key]
    return {
        "prediction": str(encoder.classes_[order[0]]),
        "confidence": float(probs[order[0]]),
        "top_predictions": [{"label": str(encoder.classes_[i]), "probability": float(probs[i])} for i in order],
        "model": {
            "key": model_key,
            "method": method,
            "setting": setting,
            "file": filename,
            "sha256": digest,
            "architecture": f"MLP {shape['inputs']}-{shape['hidden']}-{shape['outputs']} (ReLU)",
            "scaler": SCALER_FILE,
            "label_encoder": ENCODER_FILE,
        },
    }


def load_samples():
    """Rows of the demo CSV as (features dict, label). Feature order follows the scaler."""
    if not store.exists(SAMPLES_FILE):
        raise store.ArtifactMissing(SAMPLES_FILE)
    _, _, names = load_preprocessing()
    with open(store.path(SAMPLES_FILE), encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        missing = [n for n in names if n not in (reader.fieldnames or [])]
        if missing:
            raise InferenceUnavailable(f"{SAMPLES_FILE} is missing feature column(s): {missing[:5]}")
        return [({n: float(r[n]) for n in names}, r.get("Label")) for r in reader]
