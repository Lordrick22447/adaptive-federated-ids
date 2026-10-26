"""Inference with the saved PyTorch MLP, StandardScaler and LabelEncoder. No training.

Feature order is taken from the scaler's `feature_names_in_`; it is never guessed.
"""

import csv
import hashlib
import json
import math
import os
import warnings
from functools import lru_cache
from pathlib import Path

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

# Final global model of the newest completed live Flower run (f1/runs/live), read-only.
# Kept out of MODELS: it only exists after a live run has finished on this machine.
LIVE_MODEL_KEY = "live_latest"
LIVE_RUNS_DIR = Path(
    os.environ.get("FLOWER_LIVE_DIR", Path(__file__).resolve().parent.parent / "f1" / "runs" / "live")
)
LIVE_MODEL_NOTE = (
    "Final global model of a short live Flower demo run (few rounds on small data subsets). "
    "Expect weaker predictions than the saved artifact models; not a research model."
)
STRATEGY_LABELS = {"fedavg": "FedAvg", "quality_aware": "Quality-aware"}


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


def latest_live_run():
    """Newest folder in LIVE_RUNS_DIR whose status.json reports completion and that has a model."""
    if not LIVE_RUNS_DIR.is_dir():
        return None
    # Run folders are named <YYYYmmdd-HHMMSS>_<strategy>, so name order is time order.
    for run_dir in sorted((d for d in LIVE_RUNS_DIR.iterdir() if d.is_dir()), reverse=True):
        try:
            status = json.loads((run_dir / "status.json").read_text(encoding="utf-8"))
            config = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if status.get("completed") and (run_dir / "global_model.pt").is_file():
            return {"dir": run_dir, "config": config}
    return None


def model_keys():
    return [*MODELS, LIVE_MODEL_KEY]


def resolve_model(key):
    """Where a model key's weights come from, plus the provenance to report with predictions."""
    if key in MODELS:
        filename, method, setting = MODELS[key]
        return {"path": None, "file": filename, "method": method, "setting": setting, "run": None}
    if key != LIVE_MODEL_KEY:
        raise KeyError(key)
    run = latest_live_run()
    if run is None:
        raise InferenceUnavailable(f"No completed live Flower run with a saved model in {LIVE_RUNS_DIR.name}/.")
    cfg = run["config"]
    folder = f"f1/runs/live/{run['dir'].name}"
    return {
        "path": str(run["dir"] / "global_model.pt"),
        "file": f"{folder}/global_model.pt",
        "method": f"Latest live run: {STRATEGY_LABELS.get(cfg.get('strategy'), cfg.get('strategy'))}",
        "setting": "live",
        "run": {
            "folder": folder,
            "strategy": cfg.get("strategy"),
            "rounds": cfg.get("rounds"),
            "train-fraction": cfg.get("train-fraction"),
            "max-test-rows": cfg.get("max-test-rows"),
            "seed": cfg.get("seed"),
            "note": LIVE_MODEL_NOTE,
        },
    }


@lru_cache(maxsize=16)
def load_model(key, path=None):
    """Load a model by key; `path` (live runs) makes the cache follow the actual file loaded."""
    if path is None:
        if key not in MODELS:
            raise KeyError(key)
        filename = MODELS[key][0]
        if not store.exists(filename):
            raise InferenceUnavailable(f"Artifact not found: {filename}")
        model_path = store.path(filename)
    else:
        model_path = Path(path)
        filename = model_path.name
        if not model_path.is_file():
            raise InferenceUnavailable(f"Model file not found: {model_path}")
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
        state = torch.load(model_path, map_location="cpu", weights_only=True)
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
    return model, {"inputs": n_in, "hidden": n_hidden, "outputs": n_out}, _sha256(model_path)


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
    source = resolve_model(model_key)
    model, shape, digest = load_model(model_key, source["path"])
    row = validate(features, names)

    with warnings.catch_warnings():
        # Values are already in feature_names_in_ order; silence the "no feature names" warning.
        warnings.simplefilter("ignore", UserWarning)
        scaled = scaler.transform(np.array([row], dtype=np.float64))
    with torch.no_grad():
        probs = torch.softmax(model(torch.tensor(scaled, dtype=torch.float32)), dim=1)[0]

    order = torch.argsort(probs, descending=True)[:top_k].tolist()
    return {
        "prediction": str(encoder.classes_[order[0]]),
        "confidence": float(probs[order[0]]),
        "top_predictions": [{"label": str(encoder.classes_[i]), "probability": float(probs[i])} for i in order],
        "model": {
            "key": model_key,
            "method": source["method"],
            "setting": source["setting"],
            "file": source["file"],
            "sha256": digest,
            "run": source["run"],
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
