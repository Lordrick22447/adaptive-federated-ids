import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

import artifact_store  # noqa: E402
import main  # noqa: E402

client = TestClient(main.app)

ENDPOINTS = ["/api/dashboard", "/api/clients", "/api/clients/client-1",
             "/api/model", "/api/dataset", "/api/experiments"]


def test_endpoints_return_artifact_backed_data():
    for url in ENDPOINTS:
        res = client.get(url)
        assert res.status_code == 200, url
        body = res.json()
        assert body["status"] in ("ok", "partial"), url
        assert body["sources"], url
        assert body["flower"] == "not integrated"


def test_client_count_comes_from_distribution_csv():
    expected = artifact_store.read_csv("non_iid_client_distribution.csv")
    assert len(client.get("/api/clients").json()["clients"]) == len(expected)
    assert client.get("/api/dashboard").json()["simulatedClients"] == len(expected)


def test_no_fabricated_live_fields():
    body = client.get("/api/dashboard").json()
    for field in ("connectedClients", "communicationRound", "detectedAttacks"):
        assert body[field] is None
        assert field in body["unavailable"]
    assert client.get("/api/model").json()["rocAuc"] is None


def test_values_match_saved_metrics():
    qa = artifact_store.read_json("quality_aware_metrics.json")
    model = client.get("/api/model").json()
    assert model["accuracy"] == qa["accuracy"]
    assert model["macroF1"] == qa["macro_f1"]
    assert model["featureCount"] == 70


def test_client_percentages_sum_to_100():
    d = client.get("/api/clients/client-1").json()
    assert abs(d["benignPercent"] + d["attackPercent"] - 100) < 0.05
    assert sum(c["count"] for c in d["classDistribution"]) == d["samples"]


def test_unknown_client_is_404():
    assert client.get("/api/clients/client-99").status_code == 404


def test_predict_not_implemented():
    assert client.post("/api/predict", json={}).status_code in (404, 405)


def test_missing_artifacts_return_503(tmp_path, monkeypatch):
    monkeypatch.setattr(artifact_store, "ARTIFACTS_DIR", tmp_path)
    res = client.get("/api/experiments")
    assert res.status_code == 503
    assert res.json()["detail"]["status"] == "unavailable"
