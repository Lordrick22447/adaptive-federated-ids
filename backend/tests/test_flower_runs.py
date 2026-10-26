import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402

client = TestClient(main.app)


def make_run(root, name, strategy, accuracy, macro_f1, completed=True, rounds=1, max_train_rows=2000):
    d = root / name
    d.mkdir()
    (d / "config.json").write_text(json.dumps({
        "strategy": strategy, "rounds": rounds, "num-clients": 5, "max-train-rows": max_train_rows,
        "max-eval-rows": 1000, "max-test-rows": 5000, "local-epochs": 1, "seed": 42,
    }))
    (d / "status.json").write_text(json.dumps({"completed": completed, "rounds": rounds}))
    (d / "test_metrics.csv").write_text(
        "round,test-rows,loss,accuracy,macro_f1,weighted_f1\n"
        "0,5000,2.6,0.08,0.01,0.15\n"
        f"1,5000,2.0,{accuracy},{macro_f1},0.81\n"
    )
    (d / "client_train_metrics.csv").write_text(
        "num-examples,client-id,val-macro-f1,round,fedavg-weight\n"
        "2000,1,0.12,1,0.5\n"
        "2000,2,0.20,1,0.5\n"
    )
    return d


def test_returns_real_final_round_values(tmp_path, monkeypatch):
    make_run(tmp_path, "20260101-000000_fedavg", "fedavg", 0.8534, 0.1709)
    make_run(tmp_path, "20260101-000100_quality_aware", "quality_aware", 0.8564, 0.1773)
    monkeypatch.setattr(main, "FLOWER_RUNS_DIR", tmp_path)

    body = client.get("/api/flower-runs").json()
    assert body["count"] == 2
    by_strategy = {r["strategy"]: r for r in body["runs"]}
    assert by_strategy["fedavg"]["final"]["accuracy"] == 0.8534
    assert by_strategy["quality_aware"]["final"]["macroF1"] == 0.1773
    assert by_strategy["fedavg"]["final"]["round"] == 1
    assert len(by_strategy["fedavg"]["clients"]) == 2
    assert "not research conclusions" in body["note"]


def test_smoke_runs_are_flagged_preliminary(tmp_path, monkeypatch):
    make_run(tmp_path, "a_fedavg", "fedavg", 0.85, 0.17)
    make_run(tmp_path, "b_fedavg", "fedavg", 0.9, 0.5, rounds=10, max_train_rows=0)
    monkeypatch.setattr(main, "FLOWER_RUNS_DIR", tmp_path)
    runs = {r["id"]: r for r in client.get("/api/flower-runs").json()["runs"]}
    assert runs["a_fedavg"]["preliminary"] is True
    # max-eval-rows/max-test-rows are still limited in the helper, so this stays preliminary.
    assert runs["b_fedavg"]["preliminary"] is True


def test_incomplete_and_malformed_runs_are_skipped(tmp_path, monkeypatch):
    make_run(tmp_path, "ok_fedavg", "fedavg", 0.85, 0.17)
    make_run(tmp_path, "unfinished_fedavg", "fedavg", 0.85, 0.17, completed=False)
    (tmp_path / "empty_dir").mkdir()
    broken = make_run(tmp_path, "broken_fedavg", "fedavg", 0.85, 0.17)
    (broken / "config.json").write_text("{not json")
    monkeypatch.setattr(main, "FLOWER_RUNS_DIR", tmp_path)
    body = client.get("/api/flower-runs").json()
    assert [r["id"] for r in body["runs"]] == ["ok_fedavg"]


def test_missing_runs_dir_is_503(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "FLOWER_RUNS_DIR", tmp_path / "nope")
    assert client.get("/api/flower-runs").status_code == 503


def test_endpoint_is_read_only(tmp_path, monkeypatch):
    make_run(tmp_path, "ok_fedavg", "fedavg", 0.85, 0.17)
    before = {p: p.stat().st_mtime_ns for p in tmp_path.rglob("*")}
    monkeypatch.setattr(main, "FLOWER_RUNS_DIR", tmp_path)
    client.get("/api/flower-runs")
    assert {p: p.stat().st_mtime_ns for p in tmp_path.rglob("*")} == before
    assert client.post("/api/flower-runs").status_code == 405
