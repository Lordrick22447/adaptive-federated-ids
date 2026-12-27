import csv
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import artifact_store as store  # noqa: E402
import detector  # noqa: E402
import inference  # noqa: E402
from main import app  # noqa: E402

client = TestClient(app)
has_run = detector._smote_run("quality_aware") is not None and detector.TEST_FILE.is_file()
local_only = pytest.mark.skipif(not has_run, reason="needs local f1/data and f1/runs")


@local_only
def test_overview_matches_the_saved_run():
    d = client.get("/api/detector").json()
    run = detector._smote_run("quality_aware")
    final = list(csv.DictReader(open(run / "test_metrics.csv", encoding="utf-8")))[-1]
    assert d["heldOut"] and d["flows"] == 50000
    assert d["correctClass"] / d["flows"] == pytest.approx(float(final["accuracy"]), abs=1e-4)
    assert d["attacks"] + d["benign"] == d["flows"]
    per_class = {r["label"]: r for r in csv.DictReader(open(run / "test_per_class_final.csv", encoding="utf-8"))}
    for c in d["classes"]:
        assert c["flows"] == int(per_class[c["name"]]["support"])
        if c["flows"]:
            assert c["named"] / c["flows"] == pytest.approx(float(per_class[c["name"]]["recall"]), abs=2e-2)


def test_flows_are_recorded_rows_and_wrap():
    d = client.get("/api/detector").json()
    r = client.get("/api/detector/flows", params={"start": d["flows"] - 1, "count": 2}).json()
    assert [f["id"] for f in r["flows"]] == [d["flows"] - 1, 0] and r["next"] == 1


def test_attack_filter_returns_only_that_class():
    r = client.get("/api/detector/flows", params={"attack": "DDoS", "count": 5}).json()
    assert r["flows"] and {f["actual"] for f in r["flows"]} == {"DDoS"}
    assert client.get("/api/detector/flows", params={"attack": "Nope"}).status_code == 404


def test_explain_agrees_with_the_stream_and_probabilities_sum_to_one():
    listed = client.get("/api/detector/flows", params={"attack": "PortScan", "count": 1}).json()["flows"][0]
    d = client.get(f"/api/detector/flows/{listed['id']}").json()
    assert d["verdict"] == listed["verdict"] == d["probabilities"][0]["label"]
    assert sum(p["probability"] for p in d["probabilities"]) == pytest.approx(1, abs=1e-4)
    assert len(d["hidden"]) == 128 and len(d["features"]) == 70
    assert all(r["contribution"] > 0 for r in d["reasons"])
    assert client.get("/api/detector/flows/99999999").status_code == 404


@local_only
def test_training_replay_weights_sum_to_one_every_round():
    d = client.get("/api/training-replay").json()
    for run in d["runs"].values():
        assert [r["round"] for r in run["rounds"]] == list(range(11))
        for r in run["rounds"][1:]:
            assert len(r["sites"]) == 5 and sum(s["weight"] for s in r["sites"]) == pytest.approx(1, abs=1e-6)
    assert len(d["sites"]) == 5 and d["model"]["parameters"] == 70 * 128 + 128 + 128 * 15 + 15
