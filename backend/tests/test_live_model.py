"""'live_latest' model option: newest completed live Flower run's global model, loaded read-only.

Live runs are built in a temp folder from a copy of an existing artifact checkpoint, so the
tests do not depend on whatever live runs exist on this machine and never touch artifacts/.
"""

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

import artifact_store  # noqa: E402
import inference  # noqa: E402
import main  # noqa: E402

client = TestClient(main.app)
LIVE = inference.LIVE_MODEL_KEY


@pytest.fixture(autouse=True)
def live_dir(tmp_path, monkeypatch):
    inference.load_model.cache_clear()
    d = tmp_path / "live"
    d.mkdir()
    monkeypatch.setattr(inference, "LIVE_RUNS_DIR", d)
    yield d
    inference.load_model.cache_clear()


def make_run(live, name, checkpoint="centralised_mlp.pt", completed=True, strategy="fedavg"):
    run = live / name
    run.mkdir()
    shutil.copy(artifact_store.path(checkpoint), run / "global_model.pt")
    (run / "config.json").write_text(json.dumps(
        {"strategy": strategy, "rounds": 3, "train-fraction": 0.01, "max-test-rows": 10000, "seed": 42}
    ))
    if completed:
        (run / "status.json").write_text(json.dumps({"completed": True, "rounds": 3}))
    return run


def sample(index=9):
    return client.get(f"/api/samples/{index}").json()


def test_no_live_run_is_listed_unavailable_and_predict_is_503():
    entry = next(m for m in client.get("/api/models").json()["models"] if m["key"] == LIVE)
    assert entry["available"] is False and entry["file"] is None
    res = client.post("/api/predict", json={"sample_index": 9, "model": LIVE})
    assert res.status_code == 503
    assert "No completed live Flower run" in res.json()["detail"]


def test_prediction_uses_the_live_checkpoint_with_provenance(live_dir):
    run = make_run(live_dir, "20260101-000000_fedavg")
    live = client.post("/api/predict", json={"sample_index": 9, "model": LIVE}).json()
    reference = client.post("/api/predict", json={"sample_index": 9, "model": "centralised"}).json()
    # Same weights as the copied checkpoint, so identical outputs prove the live file was loaded.
    assert live["prediction"] == reference["prediction"]
    assert live["confidence"] == pytest.approx(reference["confidence"])
    assert live["actual_label"] == sample(9)["label"]
    m = live["model"]
    assert m["key"] == LIVE and m["setting"] == "live" and m["method"] == "Latest live run: FedAvg"
    assert m["file"] == "f1/runs/live/20260101-000000_fedavg/global_model.pt"
    assert m["sha256"] == hashlib.sha256((run / "global_model.pt").read_bytes()).hexdigest()
    assert m["run"]["rounds"] == 3 and "not a research model" in m["run"]["note"]
    assert reference["model"]["run"] is None


def test_newest_completed_run_wins_and_incomplete_runs_are_skipped(live_dir):
    make_run(live_dir, "20260101-000000_fedavg")
    make_run(live_dir, "20260101-000500_quality_aware", strategy="quality_aware")
    make_run(live_dir, "20260101-001000_fedavg", completed=False)  # still running / failed
    (live_dir / "live-20260101-001000-abc.log").write_text("log")  # stray files are ignored
    entry = next(m for m in client.get("/api/models").json()["models"] if m["key"] == LIVE)
    assert entry["available"] is True
    assert entry["file"] == "f1/runs/live/20260101-000500_quality_aware/global_model.pt"
    assert entry["method"] == "Latest live run: Quality-aware"


def test_a_newer_run_replaces_a_cached_model(live_dir):
    make_run(live_dir, "20260101-000000_fedavg", checkpoint="centralised_mlp.pt")
    first = client.post("/api/predict", json={"sample_index": 9, "model": LIVE}).json()["model"]
    make_run(live_dir, "20260101-000500_fedavg", checkpoint="fedavg_global_model.pt")
    second = client.post("/api/predict", json={"sample_index": 9, "model": LIVE}).json()["model"]
    assert first["file"] != second["file"] and first["sha256"] != second["sha256"]
    assert second["sha256"] == hashlib.sha256(artifact_store.path("fedavg_global_model.pt").read_bytes()).hexdigest()


def test_corrupt_live_model_is_503(live_dir):
    run = make_run(live_dir, "20260101-000000_fedavg")
    (run / "global_model.pt").write_bytes(b"not a checkpoint")
    res = client.post("/api/predict", json={"sample_index": 9, "model": LIVE})
    assert res.status_code == 503 and "Failed to load model" in res.json()["detail"]


def test_live_run_files_and_artifacts_are_not_modified(live_dir):
    run = make_run(live_dir, "20260101-000000_fedavg")
    watched = [run / "global_model.pt", artifact_store.path("centralised_mlp.pt")]
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in watched}
    client.post("/api/predict", json={"sample_index": 9, "model": LIVE})
    client.get("/api/models")
    assert {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in watched} == before


def test_unknown_model_still_400():
    assert client.post("/api/predict", json={"sample_index": 9, "model": "nope"}).status_code == 400
