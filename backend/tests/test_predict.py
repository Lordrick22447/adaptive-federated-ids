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


@pytest.fixture(autouse=True)
def clear_caches():
    inference.load_preprocessing.cache_clear()
    inference.load_model.cache_clear()
    yield
    inference.load_preprocessing.cache_clear()
    inference.load_model.cache_clear()


def sample(index=0):
    res = client.get(f"/api/samples/{index}")
    assert res.status_code == 200
    return res.json()


def test_feature_order_comes_from_scaler():
    scaler, _, names = inference.load_preprocessing()
    assert names == list(scaler.feature_names_in_)
    assert len(names) == 70
    assert list(sample()["features"]) == names


def test_samples_listing():
    body = client.get("/api/samples").json()
    assert body["count"] == 200
    assert "not a verified independent test set" in body["note"]


def test_predict_on_sample_returns_label_separately():
    s = sample(0)
    res = client.post("/api/predict", json={"features": s["features"], "sample_index": 0})
    assert res.status_code == 200, res.text
    body = res.json()
    _, encoder, _ = inference.load_preprocessing()
    assert body["prediction"] in list(encoder.classes_)
    assert 0.0 <= body["confidence"] <= 1.0
    assert body["confidence"] == body["top_predictions"][0]["probability"]
    assert body["actual_label"] == s["label"]
    assert body["model"]["file"] == "noniid_quality_aware_global_model.pt"
    assert body["model"]["architecture"] == "MLP 70-128-15 (ReLU)"
    assert len(body["model"]["sha256"]) == 64


def test_probabilities_sum_to_one():
    s = sample(1)
    top = inference.predict(s["features"], top_k=15)["top_predictions"]
    assert abs(sum(p["probability"] for p in top) - 1) < 1e-5


def test_every_saved_model_loads_and_predicts():
    s = sample(2)
    for key in inference.MODELS:
        res = client.post("/api/predict", json={"features": s["features"], "model": key})
        assert res.status_code == 200, (key, res.text)


def test_edited_sample_has_no_actual_label():
    s = sample(0)
    features = dict(s["features"])
    first = next(iter(features))
    features[first] += 1
    body = client.post("/api/predict", json={"features": features, "sample_index": 0}).json()
    assert body["actual_label"] is None


def test_predict_without_sample_has_no_actual_label():
    body = client.post("/api/predict", json={"features": sample(0)["features"]}).json()
    assert body["actual_label"] is None


@pytest.mark.parametrize("mutate, expected", [
    (lambda f: f.pop(next(iter(f))), "Missing"),
    (lambda f: f.__setitem__("Not A Feature", 1.0), "Unknown feature"),
    (lambda f: f.__setitem__(next(iter(f)), "abc"), "must be a number"),
    (lambda f: f.__setitem__(next(iter(f)), True), "must be a number"),
    (lambda f: f.__setitem__(next(iter(f)), None), "must be a number"),
])
def test_invalid_features_return_422(mutate, expected):
    features = dict(sample(0)["features"])
    mutate(features)
    res = client.post("/api/predict", json={"features": features})
    assert res.status_code == 422
    assert any(expected in e for e in res.json()["detail"]["errors"])


def test_non_finite_value_rejected():
    names = inference.load_preprocessing()[2]
    features = dict(sample(0)["features"])
    features[names[0]] = float("inf")
    with pytest.raises(inference.InvalidInput, match="finite"):
        inference.validate(features, names)


def test_features_must_be_object():
    res = client.post("/api/predict", json={"features": [1, 2, 3]})
    assert res.status_code == 422


def test_unknown_model_is_400():
    res = client.post("/api/predict", json={"features": sample(0)["features"], "model": "nope"})
    assert res.status_code == 400


def test_sample_out_of_range_is_404():
    assert client.get("/api/samples/999").status_code == 404


def _copy_artifacts(tmp_path, exclude):
    # Drop anything already loaded so the copied (incomplete) directory is what gets read.
    inference.load_preprocessing.cache_clear()
    inference.load_model.cache_clear()
    for p in artifact_store.ARTIFACTS_DIR.iterdir():
        if p.is_file() and p.name not in exclude:
            shutil.copy(p, tmp_path / p.name)


def test_missing_model_file_returns_503(tmp_path, monkeypatch):
    features = sample(0)["features"]
    _copy_artifacts(tmp_path, exclude={"noniid_quality_aware_global_model.pt"})
    monkeypatch.setattr(artifact_store, "ARTIFACTS_DIR", tmp_path)
    res = client.post("/api/predict", json={"features": features})
    assert res.status_code == 503
    assert "noniid_quality_aware_global_model.pt" in res.json()["detail"]


def test_missing_scaler_returns_503(tmp_path, monkeypatch):
    features = sample(0)["features"]
    _copy_artifacts(tmp_path, exclude={"standard_scaler.joblib"})
    monkeypatch.setattr(artifact_store, "ARTIFACTS_DIR", tmp_path)
    res = client.post("/api/predict", json={"features": features})
    assert res.status_code == 503
    assert "standard_scaler.joblib" in res.json()["detail"]


def test_corrupt_model_returns_503(tmp_path, monkeypatch):
    features = sample(0)["features"]
    _copy_artifacts(tmp_path, exclude=set())
    (tmp_path / "noniid_quality_aware_global_model.pt").write_bytes(b"not a checkpoint")
    monkeypatch.setattr(artifact_store, "ARTIFACTS_DIR", tmp_path)
    res = client.post("/api/predict", json={"features": features})
    assert res.status_code == 503
    assert "Failed to load model" in res.json()["detail"]


@pytest.mark.parametrize("body", [
    {"features": {}, "model": "noniid_quality_aware", "sample_index": 9},
    {"model": "noniid_quality_aware", "sample_index": 9},
])
def test_sample_index_alone_predicts_from_stored_row(body):
    # Regression: an empty/omitted `features` with a sample_index used to return 422.
    res = client.post("/api/predict", json=body)
    assert res.status_code == 200, res.text
    result = res.json()
    s = sample(9)
    expected = inference.predict(s["features"], "noniid_quality_aware")
    assert result["prediction"] == expected["prediction"]
    assert result["confidence"] == expected["confidence"]
    assert result["actual_label"] == s["label"]
    assert result["sample_index"] == 9
    assert result["model"]["key"] == "noniid_quality_aware"


def test_sample_index_respects_model_selection():
    body = client.post("/api/predict", json={"sample_index": 9, "model": "centralised"}).json()
    assert body["model"]["file"] == "centralised_mlp.pt"


def test_sample_index_with_invalid_explicit_features_still_validated():
    res = client.post("/api/predict", json={"features": {"Not A Feature": 1.0}, "sample_index": 9})
    assert res.status_code == 422


def test_no_features_and_no_sample_is_422():
    res = client.post("/api/predict", json={"model": "noniid_quality_aware"})
    assert res.status_code == 422
    assert "sample_index" in res.json()["detail"]["errors"][0]


def test_empty_features_without_sample_is_422():
    assert client.post("/api/predict", json={"features": {}}).status_code == 422


def test_predict_sample_out_of_range_is_404():
    assert client.post("/api/predict", json={"sample_index": 999}).status_code == 404
