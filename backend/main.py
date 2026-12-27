"""FastAPI backend serving saved ML artifacts to the React dashboard.

Every value comes from a file in ARTIFACTS_DIR. Fields with no backing artifact are
returned as null and listed under "unavailable" with the reason. No training and no
live federation. POST /api/predict runs the saved MLP (see inference.py).
"""

import csv
import json
import os
import statistics
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

import artifact_store as store
import detector
import findings
import flower_live
import inference
import log_check


def _warm_up():
    """Load the detector in the background so the first page view is not slow."""
    try:
        detector.overview()
    except Exception:  # noqa: BLE001 - the endpoints report the real reason when called
        pass


@asynccontextmanager
async def lifespan(_app):
    threading.Thread(target=_warm_up, daemon=True).start()
    yield


app = FastAPI(title="Adaptive Quality-Aware FL IDS — Artifact API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

INITIAL = "initial"
NON_IID = "non-iid"


class Response:
    """Collects data, the artifact files it came from, and fields that are unavailable."""

    def __init__(self):
        self.data = {}
        self.sources = set()
        self.unavailable = {}

    def load(self, loader, filename):
        try:
            value = loader(filename)
        except store.ArtifactMissing:
            self.unavailable[filename] = "Artifact file not found."
            return None
        self.sources.add(filename)
        return value

    def missing(self, field, reason):
        self.data[field] = None
        self.unavailable[field] = reason

    def build(self):
        if not self.sources:
            raise HTTPException(
                status_code=503,
                detail={"status": "unavailable", "unavailable": self.unavailable},
            )
        return {
            "status": "partial" if self.unavailable else "ok",
            "mode": "offline-artifacts",
            "flower": "Integrated (simulation)",
            **self.data,
            "sources": sorted(self.sources),
            "unavailable": self.unavailable,
        }


def client_id(name):
    # "Client 1" -> "client-1"
    return name.strip().lower().replace(" ", "-")


def class_columns(row):
    return {k: v for k, v in row.items() if k not in ("Client", "Total Samples")}


def dominant_attack(counts):
    attacks = {k: v for k, v in counts.items() if k != "BENIGN"}
    return max(attacks, key=attacks.get) if attacks else None


def client_records(r):
    """Merge non-IID client distribution with non-IID aggregation weights."""
    dist = r.load(store.read_csv, "non_iid_client_distribution.csv")
    if dist is None:
        return None
    weights = r.load(store.read_csv, "noniid_aggregation_weights.csv") or []
    weights_by_name = {w["Client"]: w for w in weights}
    initial_weights = r.load(store.read_json, "quality_aware_aggregation_weights.json") or {}

    records = []
    for row in dist:
        counts = class_columns(row)
        total = row["Total Samples"]
        benign = counts.get("BENIGN", 0)
        w = weights_by_name.get(row["Client"], {})
        cid = client_id(row["Client"])
        records.append({
            "id": cid,
            "name": row["Client"],
            "samples": total,
            "benignPercent": round(100 * benign / total, 2) if total else None,
            "attackPercent": round(100 * (total - benign) / total, 2) if total else None,
            "dominantAttackType": dominant_attack(counts),
            "classDistribution": [{"label": k, "count": v} for k, v in counts.items()],
            "trainingSamples": w.get("Training Samples"),
            "localValidationMacroF1": w.get("Local Validation Macro F1"),
            "localValidationLoss": w.get("Local Validation Loss"),
            "fedavgWeight": w.get("FedAvg Weight"),
            "qualityRawScore": w.get("Quality Raw Score"),
            "qualityAwareWeight": w.get("Quality-aware Weight"),
            "initialQualityAwareWeight": initial_weights.get(cid.replace("-", "_")),
        })
    return records


CLIENT_UNAVAILABLE = {
    "status": "No live clients; these are simulated non-IID partitions from saved artifacts.",
    "localAccuracy": "Per-client local accuracy/precision/recall/F1 were not saved; "
                     "only local validation macro F1 and loss are available.",
    "lastUpdate": "No live training rounds.",
}


@app.get("/api/health")
def health():
    files = sorted(p.name for p in store.ARTIFACTS_DIR.glob("*") if p.is_file())
    return {
        "status": "ok" if files else "unavailable",
        "artifactsDir": str(store.ARTIFACTS_DIR),
        "artifacts": files,
        "flower": "Integrated (simulation)",
        "predict": "implemented (saved MLP, no retraining)",
    }


@app.get("/api/dashboard")
def dashboard():
    r = Response()
    qa = r.load(store.read_json, "quality_aware_metrics.json")
    rounds = r.load(store.read_csv, "fedavg_five_rounds.csv")
    dist = r.load(store.read_csv, "non_iid_client_distribution.csv")

    r.missing("connectedClients", "No live federation is running; see simulatedClients.")
    r.missing("communicationRound", "No live training round; saved runs are complete.")
    r.missing("detectedAttacks", "No live traffic is monitored.")
    r.data["simulatedClients"] = len(dist) if dist is not None else None
    if qa:
        r.data.update({
            "globalModel": "Quality-aware (initial experiment)",
            "globalAccuracy": qa.get("accuracy"),
            "globalF1": qa.get("weighted_f1"),
            "globalMacroF1": qa.get("macro_f1"),
        })
    r.data["performanceOverRoundsMethod"] = "FedAvg (initial experiment)"
    r.data["performanceOverRounds"] = [
        {
            "round": row["round"],
            "accuracy": row["accuracy"],
            "precision": None,
            "recall": None,
            "f1": row["weighted_f1"],
            "macroF1": row["macro_f1"],
            "meanLocalLoss": row["mean_local_loss"],
        }
        for row in rounds or []
    ]
    if rounds:
        r.unavailable["performanceOverRounds.precision/recall"] = "Not saved per round."
    return r.build()


@app.get("/api/clients")
def clients():
    r = Response()
    records = client_records(r)
    if records is None:
        return r.build()
    r.data["setting"] = NON_IID
    r.data["clients"] = [
        {
            "id": c["id"],
            "name": c["name"],
            "status": None,
            "dataProfile": f"Dominant attack: {c['dominantAttackType']}",
            "localSamples": c["samples"],
            "trainingSamples": c["trainingSamples"],
            "localValidationMacroF1": c["localValidationMacroF1"],
            "qualityAwareWeight": c["qualityAwareWeight"],
            "fedavgWeight": c["fedavgWeight"],
        }
        for c in records
    ]
    r.unavailable.update(CLIENT_UNAVAILABLE)
    return r.build()


@app.get("/api/clients/{cid}")
def client_details(cid: str):
    r = Response()
    records = client_records(r)
    if records is None:
        return r.build()
    match = next((c for c in records if c["id"] == cid), None)
    if match is None:
        raise HTTPException(status_code=404, detail=f"Client not found: {cid}")
    r.data["setting"] = NON_IID
    r.data.update(match)
    r.unavailable.update(CLIENT_UNAVAILABLE)
    return r.build()


@app.get("/api/model")
def model():
    r = Response()
    central = r.load(store.read_json, "centralised_mlp_metrics.json")
    qa = r.load(store.read_json, "quality_aware_metrics.json")
    report = r.load(store.read_csv, "quality_aware_classification_report.csv")
    rounds = r.load(store.read_csv, "fedavg_five_rounds.csv")
    comparison = r.load(store.read_csv, "initial_method_comparison.csv")

    model_files = [
        "centralised_mlp.pt", "fedavg_global_model.pt", "quality_aware_global_model.pt",
        "noniid_fedavg_global_model.pt", "noniid_quality_aware_global_model.pt",
    ]
    r.data["savedModels"] = [
        {"file": f, "available": store.exists(f),
         "sizeBytes": store.path(f).stat().st_size if store.exists(f) else None}
        for f in model_files
    ]
    r.data["architecture"] = "MLP (PyTorch)"
    if central:
        r.data["featureCount"] = central.get("feature_count")
        r.data["classCount"] = central.get("class_count")
    r.unavailable["layers"] = "Layer sizes are not recorded in metric artifacts; requires loading the .pt file."
    r.missing("trainingStatus", "Training status is not tracked; all runs are completed offline.")
    r.missing("rocAuc", "ROC-AUC was not saved.")
    r.missing("validationLoss", "Per-round validation loss was not saved for federated runs.")

    if qa:
        r.data.update({
            "globalModel": "Quality-aware (initial experiment)",
            "accuracy": qa.get("accuracy"),
            "precision": qa.get("precision_weighted"),
            "recall": qa.get("recall_weighted"),
            "f1": qa.get("weighted_f1"),
            "macroF1": qa.get("macro_f1"),
        })
    if report:
        r.data["classificationReport"] = [
            {"label": row[""], "precision": row["precision"], "recall": row["recall"],
             "f1": row["f1-score"], "support": int(row["support"])}
            for row in report
        ]
    r.data["convergenceMethod"] = "FedAvg (initial experiment)"
    r.data["convergence"] = [
        {"round": row["round"], "trainingLoss": row["mean_local_loss"], "validationLoss": None}
        for row in rounds or []
    ]
    rows = []
    if central:
        rows.append({"method": "Centralised MLP", "accuracy": central.get("test_accuracy"),
                     "f1": central.get("test_weighted_f1"), "macroF1": None})
    for row in comparison or []:
        rows.append({"method": row["method"], "accuracy": row["accuracy"],
                     "f1": row["weighted_f1"], "macroF1": row["macro_f1"], "round": row["round"]})
    r.data["comparison"] = rows
    return r.build()


@app.get("/api/dataset")
def dataset():
    r = Response()
    central = r.load(store.read_json, "centralised_mlp_metrics.json")
    dist = r.load(store.read_csv, "non_iid_client_distribution.csv")
    report = r.load(store.read_csv, "quality_aware_classification_report.csv")

    r.missing("name", "Dataset name is not recorded in the artifacts.")
    r.missing("csvSources", "Source CSV list is not recorded in the artifacts.")
    if central:
        r.data["featureCount"] = central.get("feature_count")
        r.data["numClasses"] = central.get("class_count")
        r.data["centralisedSampleSize"] = central.get("sample_size")
        r.data["randomSeed"] = central.get("random_seed")
    if dist:
        totals = {}
        for row in dist:
            for label, count in class_columns(row).items():
                totals[label] = totals.get(label, 0) + count
        partition_total = sum(row["Total Samples"] for row in dist)
        attack_counts = {k: v for k, v in totals.items() if k != "BENIGN"}
        present = {k: v for k, v in attack_counts.items() if v > 0}
        r.data.update({
            "classDistributionSource": "Sum of non-IID client partitions",
            "partitionRecords": partition_total,
            "benignRecords": totals.get("BENIGN", 0),
            "attackRecords": partition_total - totals.get("BENIGN", 0),
            "mostFrequentAttack": max(present, key=present.get) if present else None,
            "leastFrequentAttack": min(present, key=present.get) if present else None,
            "classDistribution": [{"label": k, "count": v} for k, v in totals.items()],
        })
    if report:
        r.data["testClassSupport"] = [
            {"label": row[""], "count": int(row["support"])} for row in report
        ]
    return r.build()


@app.get("/api/experiments")
def experiments():
    r = Response()
    central = r.load(store.read_json, "centralised_mlp_metrics.json")
    qa = r.load(store.read_json, "quality_aware_metrics.json")
    initial = r.load(store.read_csv, "initial_method_comparison.csv")
    noniid_test = r.load(store.read_csv, "noniid_test_comparison.csv")
    noniid_rounds = r.load(store.read_csv, "noniid_method_comparison.csv")
    per_class = r.load(store.read_csv, "noniid_per_class_comparison.csv")
    repeat = r.load(store.read_csv, "noniid_repeatability_results.csv")
    summary = r.load(store.read_two_level_summary, "noniid_repeatability_summary.csv")
    paired = r.load(store.read_csv, "noniid_paired_macro_f1.csv")

    results = []
    if central:
        results.append({
            "method": "Centralised MLP", "setting": "centralised",
            "accuracy": central.get("test_accuracy"),
            "precision": central.get("test_weighted_precision"),
            "recall": central.get("test_weighted_recall"),
            "f1": central.get("test_weighted_f1"), "macroF1": None,
            "communicationRounds": None,
        })
    for row in initial or []:
        is_qa = row["method"] == "Quality-aware"
        results.append({
            "method": row["method"], "setting": INITIAL,
            "accuracy": row["accuracy"],
            "precision": qa.get("precision_weighted") if is_qa and qa else None,
            "recall": qa.get("recall_weighted") if is_qa and qa else None,
            "f1": row["weighted_f1"], "macroF1": row["macro_f1"],
            "communicationRounds": row["round"],
        })
    for row in noniid_test or []:
        results.append({
            "method": row["Method"], "setting": NON_IID,
            "accuracy": row["Accuracy"], "precision": None, "recall": None,
            "macroPrecision": row["Macro Precision"],
            "f1": row["Weighted F1"], "macroF1": row["Macro F1"],
            "communicationRounds": None,
        })
    r.data["metricNotes"] = {
        "precision/recall/f1": "Weighted averages unless prefixed 'macro'.",
    }
    r.data["results"] = results
    r.unavailable["rocAuc"] = "ROC-AUC was not saved."
    r.unavailable["trainingTime"] = "Training time was not saved."
    r.unavailable["centralised.macroF1"] = "Not in centralised_mlp_metrics.json."

    r.data["nonIid"] = {
        "rounds": noniid_rounds or [],
        "perClass": per_class or [],
        "repeatability": {
            "runs": repeat or [],
            "summary": summary or {},
            "pairedMacroF1": paired or [],
        },
    }
    return r.build()


class PredictRequest(BaseModel):
    # Optional when sample_index is given: omitted or {} means "use the stored sample row".
    features: Any = None
    model: str = inference.DEFAULT_MODEL
    sample_index: Optional[int] = None


def _samples():
    try:
        return inference.load_samples()
    except store.ArtifactMissing as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except inference.InferenceUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def _live_model_entry():
    try:
        src = inference.resolve_model(inference.LIVE_MODEL_KEY)
    except inference.InferenceUnavailable:
        return {"key": inference.LIVE_MODEL_KEY, "file": None, "method": "Latest live run",
                "setting": "live", "available": False, "run": None}
    return {"key": inference.LIVE_MODEL_KEY, "file": src["file"], "method": src["method"],
            "setting": src["setting"], "available": True, "run": src["run"]}


@app.get("/api/models")
def models():
    return {
        "default": inference.DEFAULT_MODEL,
        "models": [
            *({"key": k, "file": f, "method": m, "setting": s, "available": store.exists(f)}
              for k, (f, m, s) in inference.MODELS.items()),
            _live_model_entry(),
        ],
    }


@app.get("/api/samples")
def samples():
    rows = _samples()
    return {
        "source": inference.SAMPLES_FILE,
        "note": inference.SAMPLES_NOTE,
        "count": len(rows),
        "samples": [{"index": i, "label": label} for i, (_, label) in enumerate(rows)],
    }


@app.get("/api/samples/{index}")
def sample(index: int):
    rows = _samples()
    if not 0 <= index < len(rows):
        raise HTTPException(status_code=404, detail=f"Sample index out of range: {index} (0–{len(rows) - 1})")
    features, label = rows[index]
    return {
        "index": index,
        "source": inference.SAMPLES_FILE,
        "note": inference.SAMPLES_NOTE,
        "features": features,
        "label": label,
    }


@app.post("/api/predict")
def predict(req: PredictRequest):
    if req.model not in inference.model_keys():
        raise HTTPException(status_code=400, detail=f"Unknown model '{req.model}'. Options: {inference.model_keys()}")

    stored = label = None
    if req.sample_index is not None:
        rows = _samples()
        if not 0 <= req.sample_index < len(rows):
            raise HTTPException(status_code=404, detail=f"Sample index out of range: {req.sample_index}")
        stored, label = rows[req.sample_index]

    use_stored = stored is not None and req.features in (None, {})
    features = stored if use_stored else req.features
    if features is None:
        raise HTTPException(
            status_code=422,
            detail={"message": "Invalid features", "errors": ["Provide 'features' or 'sample_index'."]},
        )
    try:
        result = inference.predict(features, req.model)
    except inference.InvalidInput as exc:
        raise HTTPException(status_code=422, detail={"message": "Invalid features", "errors": exc.errors}) from exc
    except inference.InferenceUnavailable as exc:
        raise HTTPException(status_code=503, detail=f"Inference unavailable: {exc}") from exc

    # The known label is reported separately and only when the predicted features are
    # exactly the stored sample row (edited values have no ground truth).
    result["actual_label"] = None
    result["sample_index"] = req.sample_index
    if stored is not None:
        if all(float(features[n]) == v for n, v in stored.items()):
            result["actual_label"] = label
            result["sample_note"] = inference.SAMPLES_NOTE
        else:
            result["sample_note"] = "Features differ from the stored sample, so no actual label applies."
    return result


# --- Flower simulation runs (read-only) -------------------------------------------------

FLOWER_RUNS_DIR = Path(
    os.environ.get("FLOWER_RUNS_DIR", Path(__file__).resolve().parent.parent / "f1" / "runs")
)
RUN_CONFIG_KEYS = ("strategy", "rounds", "num-clients", "max-train-rows", "train-fraction", "max-eval-rows",
                   "max-test-rows", "local-epochs", "lr", "batch-size", "seed")
CLIENT_KEYS = ("client-id", "num-examples", "val-macro-f1", "fedavg-weight", "quality-weight",
               "quality-score-fallback")


def _read_run_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return [{k: store._num(v) for k, v in row.items()} for row in csv.DictReader(f)]


def _read_run(run_dir):
    """One run folder written by f1/run_fedavg.py, or None if it is incomplete or unreadable."""
    try:
        status = json.loads((run_dir / "status.json").read_text(encoding="utf-8"))
        config = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
        test_rows = _read_run_csv(run_dir / "test_metrics.csv")
    except (OSError, ValueError):
        return None
    if not status.get("completed") or not test_rows:
        return None
    final = max(test_rows, key=lambda r: r.get("round") or 0)
    clients_path = run_dir / "client_train_metrics.csv"
    clients = _read_run_csv(clients_path) if clients_path.is_file() else []
    last_round = max((c.get("round") or 0 for c in clients), default=None)
    # Smoke test = a single round, or any per-client/test row limit (0 means "all rows").
    limits = [config.get(k) for k in ("max-train-rows", "max-eval-rows", "max-test-rows")]
    fraction = config.get("train-fraction") or 0
    subset = any(v not in (0, None) for v in limits) or 0 < fraction < 1
    # smoke: a single-round pipeline check; subset: multi-round run on row subsets; full: all rows.
    kind = "smoke" if (config.get("rounds") or 0) <= 1 else ("subset" if subset else "full")
    preliminary = kind != "full"
    return {
        "id": run_dir.name,
        "strategy": config.get("strategy"),
        "preliminary": preliminary,
        "kind": kind,
        "config": {k: config.get(k) for k in RUN_CONFIG_KEYS},
        "final": {
            "round": final.get("round"),
            "testRows": final.get("test-rows"),
            "accuracy": final.get("accuracy"),
            "macroF1": final.get("macro_f1"),
            "weightedF1": final.get("weighted_f1"),
            "loss": final.get("loss"),
        },
        "rounds": test_rows,
        "clients": [
            {k: c.get(k) for k in CLIENT_KEYS} for c in clients if c.get("round") == last_round
        ],
    }


@app.get("/api/flower-runs")
def flower_runs():
    if not FLOWER_RUNS_DIR.is_dir():
        raise HTTPException(status_code=503, detail=f"Flower runs directory not found: {FLOWER_RUNS_DIR.name}")
    runs = [r for d in sorted(FLOWER_RUNS_DIR.iterdir()) if d.is_dir() and (r := _read_run(d))]
    return {
        "source": "f1/runs",
        "flower": "simulation runs (Flower 1.42, f1/)",
        "note": "Smoke tests are single-round pipeline checks. Subset runs are multi-round controlled "
                "runs on per-client and test-row subsets (CPU scale). Neither is a full-dataset result "
                "or a research conclusion.",
        "count": len(runs),
        "runs": runs,
    }


# --- Controlled experiment summary (Flower controlled runs + matched centralised baseline) ---

CENTRALISED_DIR_NAME = "centralised"
FEDERATED_STRATEGIES = ("fedavg", "quality_aware")
# Settings that must be identical for runs to belong to one controlled experiment.
SIGNATURE_KEYS = ("rounds", "num-clients", "train-fraction", "max-train-rows", "max-eval-rows",
                  "max-test-rows", "local-epochs", "lr", "batch-size")
SUMMARY_METRICS = (("accuracy", "accuracy"), ("macroF1", "macro_f1"), ("weightedF1", "weighted_f1"))


def _mean_std(values):
    return {
        "mean": statistics.mean(values),
        "std": statistics.stdev(values) if len(values) > 1 else None,  # sample std (n - 1)
    }


def _summarise(runs):
    """Per-seed final metrics plus mean and sample std across seeds."""
    rows = sorted(runs, key=lambda r: r["seed"])
    return {
        "n": len(rows),
        "runs": rows,
        **{key: _mean_std([r[key] for r in rows]) for key, _ in SUMMARY_METRICS},
    }


def _round_means(runs):
    """Mean test metrics per round across seeds, for rounds every run has."""
    by_round = {}
    for run in runs:
        for row in run["rounds"]:
            by_round.setdefault(row.get("round"), []).append(row)
    out = []
    for rnd in sorted(r for r in by_round if r is not None):
        rows = by_round[rnd]
        if len(rows) != len(runs):
            continue
        out.append({"round": rnd, "loss": statistics.mean(r["loss"] for r in rows),
                    **{key: statistics.mean(r[col] for r in rows) for key, col in SUMMARY_METRICS}})
    return out


def _controlled_federated_runs():
    """Largest group of completed multi-round subset runs sharing one configuration."""
    if not FLOWER_RUNS_DIR.is_dir():
        return None, []
    groups = {}
    for d in sorted(FLOWER_RUNS_DIR.iterdir()):
        run = _read_run(d) if d.is_dir() else None
        if not run or run["kind"] != "subset" or run["strategy"] not in FEDERATED_STRATEGIES:
            continue
        sig = tuple(run["config"].get(k) for k in SIGNATURE_KEYS)
        groups.setdefault(sig, []).append(run)
    # A controlled experiment needs both strategies; ties go to the most recent group.
    complete = [(sig, runs) for sig, runs in groups.items()
                if {r["strategy"] for r in runs} == set(FEDERATED_STRATEGIES)]
    if not complete:
        return None, []
    sig, runs = max(complete, key=lambda item: (len(item[1]), max(r["id"] for r in item[1])))
    return dict(zip(SIGNATURE_KEYS, sig)), runs


def _matching_centralised_runs(signature):
    """Completed centralised baseline runs trained on the same rows and test subset."""
    root = FLOWER_RUNS_DIR / CENTRALISED_DIR_NAME
    if not root.is_dir():
        return []
    expected_epochs = (signature.get("rounds") or 0) * (signature.get("local-epochs") or 0)
    out = []
    for d in sorted(root.iterdir()):
        try:
            status = json.loads((d / "status.json").read_text(encoding="utf-8"))
            cfg = json.loads((d / "config.json").read_text(encoding="utf-8"))
            rows = _read_run_csv(d / "test_metrics.csv")
        except (OSError, ValueError):
            continue
        if not status.get("completed") or not rows:
            continue
        if (cfg.get("train-fraction") != signature.get("train-fraction")
                or cfg.get("max-test-rows") != signature.get("max-test-rows")
                or cfg.get("num-clients") != signature.get("num-clients")
                or cfg.get("epochs") != expected_epochs):
            continue
        final = max(rows, key=lambda r: r.get("epoch") or 0)
        out.append({"id": d.name, "seed": cfg.get("seed"), "testRows": final.get("test-rows"),
                    "f1LabelCount": final.get("f1_label_count"),
                    **{key: final.get(col) for key, col in SUMMARY_METRICS}})
    return out


@app.get("/api/controlled-summary")
def controlled_summary():
    signature, runs = _controlled_federated_runs()
    if signature is None:
        raise HTTPException(status_code=503,
                            detail="No completed controlled Flower runs (both strategies) found in f1/runs.")
    strategies = {}
    for name in FEDERATED_STRATEGIES:
        group = [r for r in runs if r["strategy"] == name]
        finals = [{"id": r["id"], "seed": r["config"].get("seed"), "testRows": r["final"]["testRows"],
                   **{key: r["final"][key] for key, _ in SUMMARY_METRICS}} for r in group]
        strategies[name] = {**_summarise(finals), "roundMeans": _round_means(group)}
    centralised = _matching_centralised_runs(signature)
    label_counts = {r["rounds"][-1].get("f1_label_count") for r in runs if r["rounds"]}
    test_rows = {r["final"]["testRows"] for r in runs}
    return {
        "source": "f1/runs (Flower controlled runs) and f1/runs/centralised (matched baseline)",
        "note": "Controlled CPU-scale runs on per-client subsets and a fixed test subset; not "
                "full-dataset results. The older artifacts/ results used a different test set and "
                "are not comparable.",
        "config": signature,
        "testRows": test_rows.pop() if len(test_rows) == 1 else None,
        "f1LabelCount": label_counts.pop() if len(label_counts) == 1 else None,
        "seeds": sorted({r["config"].get("seed") for r in runs}),
        "strategies": strategies,
        "centralised": _summarise(centralised) if centralised else None,
    }


@app.get("/api/findings")
def final_findings():
    """The final controlled results (balancing, heterogeneity, quality-aware vs FedAvg), read from f1/analysis."""
    try:
        return findings.load()
    except findings.FindingsUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


# --- Live detection on recorded traffic (see detector.py) -----------------------------------

def _detect(call, *args, **kwargs):
    try:
        return call(*args, **kwargs)
    except (inference.InferenceUnavailable, store.ArtifactMissing) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/detector")
def detector_overview():
    return _detect(detector.overview)


@app.get("/api/detector/flows")
def detector_flows(start: int = Query(0, ge=0), count: int = Query(20, ge=1, le=200), attack: Optional[str] = None):
    try:
        return _detect(detector.flows, start, count, attack)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"No recorded flows for '{attack}'.") from exc


@app.get("/api/detector/flows/{flow_id}")
def detector_flow(flow_id: int):
    try:
        return _detect(detector.explain, flow_id)
    except IndexError as exc:
        raise HTTPException(status_code=404, detail=f"No recorded flow {flow_id}.") from exc


@app.get("/api/log-check")
def log_check_servers():
    return _detect(log_check.servers)


@app.post("/api/log-check")
async def log_check_run(request: Request):
    body = await request.body()
    if len(body) > log_check.MAX_BYTES:
        raise HTTPException(status_code=413, detail="The log is too large (60 MB maximum).")
    try:
        return await run_in_threadpool(_detect, log_check.check, body.decode("utf-8", errors="replace"))
    except log_check.LogError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/log-check/sample")
def log_check_sample():
    return PlainTextResponse(_detect(log_check.sample), media_type="text/csv")


@app.get("/api/training-replay")
def training_replay():
    return _detect(detector.training_replay)


# --- Live Flower simulation (separate process, one at a time) -----------------------------

class LiveStartRequest(BaseModel):
    strategy: str


def _live(call, *args):
    try:
        return call(*args)
    except flower_live.LiveRunError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@app.post("/api/flower-live/start", status_code=202)
def flower_live_start(req: LiveStartRequest):
    return _live(flower_live.start, req.strategy)


@app.get("/api/flower-live")
def flower_live_latest():
    return {"settings": flower_live.SETTINGS, "strategies": list(flower_live.STRATEGIES),
            "run": _live(flower_live.status)}


@app.get("/api/flower-live/{run_id}")
def flower_live_status(run_id: str):
    return _live(flower_live.status, run_id)
