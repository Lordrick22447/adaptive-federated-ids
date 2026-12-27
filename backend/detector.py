"""Live detection for the website: the best saved federated model run over real recorded flows.

Nothing here is simulated or random. Flows are rows of f1/data/test.csv (CICIDS2017), which the
f1 runs never train on, and every verdict comes from the saved model. If those local, git-ignored
files are missing, the demo rows and default model in artifacts/ are used instead, and `heldOut`
says so. Read-only: no training.
"""

import csv
import json
import os
from functools import lru_cache
from pathlib import Path
from threading import Lock

import artifact_store as store
import inference

F1_DIR = Path(os.environ.get("F1_DIR", Path(__file__).resolve().parent.parent / "f1"))
TEST_FILE = F1_DIR / "data" / "test.csv"
SITE_MIX_FILE = F1_DIR / "analysis" / "site_mix.json"
SMOTE_RUNS = F1_DIR / "runs" / "ablation" / "smote"
DETECTOR_SEED = 42
POOL_ROWS = 50_000  # the same first 50,000 test rows the saved runs were scored on
BENIGN = "BENIGN"

# Well-known port assignments. The dataset has no IP addresses, so none are shown.
SERVICES = {20: "FTP data", 21: "FTP", 22: "SSH", 25: "SMTP", 53: "DNS", 80: "HTTP", 88: "Kerberos",
            110: "POP3", 123: "NTP", 135: "RPC", 137: "NetBIOS", 138: "NetBIOS", 139: "NetBIOS",
            143: "IMAP", 389: "LDAP", 443: "HTTPS", 445: "SMB", 465: "SMTPS", 993: "IMAPS",
            995: "POP3S", 3268: "LDAP", 3306: "MySQL", 3389: "RDP", 8080: "HTTP alt"}

_lock = Lock()


def _smote_run(strategy, seed=DETECTOR_SEED):
    """Newest completed SMOTE run folder for this strategy and seed, or None."""
    if not SMOTE_RUNS.is_dir():
        return None
    for d in sorted((p for p in SMOTE_RUNS.iterdir() if p.is_dir()), reverse=True):
        try:
            cfg = json.loads((d / "config.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if (cfg.get("strategy") == strategy and cfg.get("seed") == seed
                and (d / "status.json").is_file() and (d / "global_model.pt").is_file()):
            return d
    return None


def _model():
    """(model, description). Prefers the saved SMOTE quality-aware run, else the default artifact."""
    run = _smote_run("quality_aware")
    if run is not None:
        model, shape, _ = inference.load_model("detector", str(run / "global_model.pt"))
        info = {"name": "Federated model (quality-aware, SMOTE)", "file": f"f1/runs/ablation/smote/{run.name}"}
    else:
        model, shape, _ = inference.load_model(inference.DEFAULT_MODEL)
        info = {"name": "Federated model (quality-aware)", "file": inference.MODELS[inference.DEFAULT_MODEL][0]}
    return model, {**info, "inputs": shape["inputs"], "hidden": shape["hidden"], "outputs": shape["outputs"],
                   "parameters": sum(p.numel() for p in model.parameters())}


def _scale(x):
    import numpy as np

    scaler, _, _ = inference.load_preprocessing()
    return ((x - scaler.mean_) / scaler.scale_).astype(np.float32)


def _classify(x):
    """Raw feature matrix -> (class index, confidence) per row."""
    import torch

    model, _ = _model()
    with torch.no_grad():
        probs = torch.softmax(model(torch.from_numpy(_scale(x))), dim=1)
    conf, idx = probs.max(dim=1)
    return idx.numpy(), conf.numpy()


@lru_cache(maxsize=1)
def _load_pool():
    import numpy as np

    _, _, names = inference.load_preprocessing()
    path, held_out = (TEST_FILE, True) if TEST_FILE.is_file() else (store.path(inference.SAMPLES_FILE), False)
    if not Path(path).is_file():
        raise inference.InferenceUnavailable("No recorded traffic found (f1/data/test.csv or demo samples).")
    rows, labels = [], []
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        cols = [header.index(n) for n in names]
        label_col = header.index("Label")
        for i, r in enumerate(reader):
            if i >= POOL_ROWS:
                break
            rows.append([float(r[c]) for c in cols])
            labels.append(r[label_col])
    x, labels = np.array(rows), np.array(labels)
    # held_out: true only when both the test file and the f1-trained model are in use.
    return {"x": x, "labels": labels, "names": names, "file": f"{Path(path).parent.name}/{Path(path).name}",
            "held_out": held_out and _smote_run("quality_aware") is not None}


def _pool():
    with _lock:  # the first request and the startup warm-up must not both parse the file
        return _load_pool()


@lru_cache(maxsize=1)
def _pool_verdicts():
    pool = _pool()
    idx, conf = _classify(pool["x"])
    return inference.load_preprocessing()[1].classes_[idx], conf


def overview():
    """What the detector is, what it runs on, and how it scores on the whole pool."""
    pool = _pool()
    verdicts, _ = _pool_verdicts()
    labels = pool["labels"]
    benign = labels == BENIGN
    classes = []
    for name in inference.load_preprocessing()[1].classes_:
        mask = labels == name
        n = int(mask.sum())
        classes.append({
            "name": str(name), "flows": n,
            "flagged": int((verdicts[mask] != BENIGN).sum()),
            "named": int((verdicts[mask] == name).sum()),
        })
    attacks = int((~benign).sum())
    return {
        "model": _model()[1],
        "source": pool["file"],
        "heldOut": pool["held_out"],
        "flows": len(labels),
        "attacks": attacks,
        "attacksFlagged": int((verdicts[~benign] != BENIGN).sum()),
        "benign": int(benign.sum()),
        "falseAlarms": int((verdicts[benign] != BENIGN).sum()),
        "correctClass": int((verdicts == labels).sum()),
        "classes": classes,
    }


def _summary(i, pool, verdicts, conf):
    row = dict(zip(pool["names"], pool["x"][i].tolist()))
    port = int(row["Destination Port"])
    return {
        "id": int(i),
        "port": port,
        "service": SERVICES.get(port),
        "durationMs": row["Flow Duration"] / 1000,  # CICFlowMeter reports microseconds
        "packets": int(row["Total Fwd Packets"] + row["Total Backward Packets"]),
        "bytes": int(row["Total Length of Fwd Packets"] + row["Total Length of Bwd Packets"]),
        "verdict": str(verdicts[i]),
        "confidence": float(conf[i]),
        "actual": str(pool["labels"][i]),
    }


def flows(start=0, count=20, attack=None):
    """`count` recorded flows from position `start` (wrapping), optionally only one attack class."""
    import numpy as np

    pool = _pool()
    verdicts, conf = _pool_verdicts()
    index = np.arange(len(pool["labels"])) if attack is None else np.flatnonzero(pool["labels"] == attack)
    if not len(index):
        raise KeyError(attack)
    picked = [index[(start + k) % len(index)] for k in range(min(count, len(index)))]
    return {"start": start, "next": (start + len(picked)) % len(index), "available": int(len(index)),
            "flows": [_summary(i, pool, verdicts, conf) for i in picked]}


def explain(i):
    """One flow in full: probabilities, hidden activations, and the features that drove the verdict.

    Feature contributions are gradient x input on the scaled features (0 = the average flow), for the
    margin between the verdict and BENIGN (or the runner-up, when the verdict is BENIGN). This is a
    local approximation of the network, not a proof of cause.
    """
    import torch

    pool = _pool()
    if not 0 <= i < len(pool["labels"]):
        raise IndexError(i)
    model, _ = _model()
    scaler, encoder, names = inference.load_preprocessing()
    classes = [str(c) for c in encoder.classes_]
    raw = pool["x"][i: i + 1]
    x = torch.from_numpy(_scale(raw)).requires_grad_(True)
    hidden = model.network[1](model.network[0](x))
    logits = model.network[2](hidden)[0]
    probs = torch.softmax(logits, dim=0)
    order = torch.argsort(logits, descending=True).tolist()
    top = order[0]
    other = classes.index(BENIGN) if classes[top] != BENIGN else order[1]
    (logits[top] - logits[other]).backward()
    contribution = (x.grad[0] * x.detach()[0]).tolist()
    ranked = sorted(range(len(names)), key=lambda k: -contribution[k])[:6]
    verdicts, conf = _pool_verdicts()
    return {
        **_summary(i, pool, verdicts, conf),
        "comparedWith": classes[other],
        "reasons": [{"feature": names[k], "value": float(raw[0, k]), "average": float(scaler.mean_[k]),
                     "contribution": contribution[k]} for k in ranked if contribution[k] > 0],
        "probabilities": sorted(({"label": c, "probability": float(p)} for c, p in zip(classes, probs.tolist())),
                                key=lambda d: -d["probability"]),
        "scaled": [float(v) for v in x.detach()[0].tolist()],
        "hidden": [float(v) for v in hidden.detach()[0].tolist()],
        "features": dict(zip(names, raw[0].tolist())),
    }


def training_replay():
    """Round-by-round record of one saved federated run per strategy, plus each site's real data mix."""
    runs = {}
    for strategy in ("quality_aware", "fedavg"):
        run = _smote_run(strategy)
        if run is None:
            raise inference.InferenceUnavailable("The saved SMOTE runs (f1/runs/ablation/smote) are not on this machine.")
        cfg = json.loads((run / "config.json").read_text(encoding="utf-8"))
        with open(run / "client_train_metrics.csv", encoding="utf-8", newline="") as f:
            clients = list(csv.DictReader(f))
        with open(run / "test_metrics.csv", encoding="utf-8", newline="") as f:
            tests = list(csv.DictReader(f))
        weight_col = "quality-weight" if strategy == "quality_aware" else "fedavg-weight"
        rounds = []
        for t in tests:
            n = int(t["round"])
            rounds.append({
                "round": n, "accuracy": float(t["accuracy"]), "macroF1": float(t["macro_f1"]),
                "sites": [{
                    "client": int(c["client-id"]), "rows": int(c["num-examples"]),
                    "synthetic": int(float(c["synthetic-rows"])), "valMacroF1": float(c["val-macro-f1"]),
                    "loss": float(c["train-loss"]), "weight": float(c[weight_col]),
                } for c in sorted(clients, key=lambda c: int(c["client-id"])) if int(c["round"]) == n],
            })
        runs[strategy] = {"folder": f"f1/runs/ablation/smote/{run.name}", "seed": cfg["seed"], "rounds": rounds,
                          "trainFraction": cfg["train-fraction"], "batchSize": cfg["batch-size"]}
    mix = json.loads(SITE_MIX_FILE.read_text(encoding="utf-8")) if SITE_MIX_FILE.is_file() else None
    return {"runs": runs, "sites": mix["sites"] if mix else [], "model": _model()[1]}
