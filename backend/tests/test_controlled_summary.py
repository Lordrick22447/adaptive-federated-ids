import json
import statistics
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402

client = TestClient(main.app)

CONTROLLED = {"rounds": 10, "num-clients": 5, "train-fraction": 0.05, "max-train-rows": None,
              "max-eval-rows": 1000, "max-test-rows": 50000, "local-epochs": 1, "lr": 0.001, "batch-size": 256}


def fl_run(root, name, strategy, seed, final_macro, cfg=CONTROLLED, completed=True):
    d = root / name
    d.mkdir()
    (d / "config.json").write_text(json.dumps({**cfg, "strategy": strategy, "seed": seed}))
    (d / "status.json").write_text(json.dumps({"completed": completed}))
    lines = ["round,test-rows,loss,accuracy,macro_f1,weighted_f1,f1_label_count"]
    for r in range(cfg["rounds"] + 1):
        macro = final_macro if r == cfg["rounds"] else 0.01 * r
        lines.append(f"{r},{cfg['max-test-rows']},{2.0 - 0.1 * r},{0.9 + 0.001 * r},{macro},0.95,12")
    (d / "test_metrics.csv").write_text("\n".join(lines) + "\n")


def cen_run(root, name, seed, macro, fraction=0.05, epochs=10, test_rows=50000):
    d = root / "centralised" / name
    d.mkdir(parents=True)
    (d / "config.json").write_text(json.dumps({"strategy": "centralised", "seed": seed, "epochs": epochs,
                                               "train-fraction": fraction, "max-test-rows": test_rows,
                                               "num-clients": 5}))
    (d / "status.json").write_text(json.dumps({"completed": True}))
    (d / "test_metrics.csv").write_text(
        "epoch,test-rows,loss,accuracy,macro_f1,weighted_f1,f1_label_count\n"
        f"0,{test_rows},2.6,0.08,0.01,0.15,12\n{epochs},{test_rows},0.05,0.98,{macro},0.98,12\n")


@pytest.fixture
def runs(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "FLOWER_RUNS_DIR", tmp_path)
    return tmp_path


def controlled_set(root):
    for i, (seed, fa, qa) in enumerate([(21, 0.56, 0.51), (42, 0.50, 0.50), (123, 0.56, 0.56)]):
        fl_run(root, f"2026010{i}-000000_fedavg", "fedavg", seed, fa)
        fl_run(root, f"2026010{i}-000100_quality_aware", "quality_aware", seed, qa)


def test_summarises_the_controlled_runs_and_matching_centralised(runs):
    controlled_set(runs)
    cen_run(runs, "c21", 21, 0.70)
    cen_run(runs, "c42", 42, 0.69)
    cen_run(runs, "other_fraction", 7, 0.99, fraction=0.5)  # different data: excluded
    cen_run(runs, "other_epochs", 8, 0.99, epochs=3)       # different schedule: excluded
    body = client.get("/api/controlled-summary").json()

    assert body["config"]["rounds"] == 10 and body["testRows"] == 50000 and body["f1LabelCount"] == 12
    assert body["seeds"] == [21, 42, 123]
    fedavg = body["strategies"]["fedavg"]
    assert fedavg["n"] == 3
    assert fedavg["macroF1"]["mean"] == pytest.approx(statistics.mean([0.56, 0.50, 0.56]))
    assert fedavg["macroF1"]["std"] == pytest.approx(statistics.stdev([0.56, 0.50, 0.56]))
    assert [r["seed"] for r in fedavg["runs"]] == [21, 42, 123]
    assert len(fedavg["roundMeans"]) == 11 and fedavg["roundMeans"][-1]["macroF1"] == pytest.approx(fedavg["macroF1"]["mean"])
    cen = body["centralised"]
    assert cen["n"] == 2 and {r["id"] for r in cen["runs"]} == {"c21", "c42"}
    assert cen["macroF1"]["mean"] == pytest.approx(0.695)


def test_ignores_smoke_incomplete_and_smaller_config_groups(runs):
    controlled_set(runs)
    smoke = {**CONTROLLED, "rounds": 1, "max-train-rows": 2000, "train-fraction": 0.0, "max-test-rows": 5000}
    fl_run(runs, "smoke_fedavg", "fedavg", 42, 0.99, cfg=smoke)
    fl_run(runs, "unfinished_fedavg", "fedavg", 42, 0.99, completed=False)
    other = {**CONTROLLED, "rounds": 3}
    fl_run(runs, "z_other_fedavg", "fedavg", 1, 0.99, cfg=other)
    fl_run(runs, "z_other_quality_aware", "quality_aware", 1, 0.99, cfg=other)
    body = client.get("/api/controlled-summary").json()
    assert body["config"]["rounds"] == 10
    assert body["strategies"]["fedavg"]["n"] == 3
    assert all(r["macroF1"] < 0.9 for r in body["strategies"]["fedavg"]["runs"])
    assert body["centralised"] is None


def test_needs_both_strategies(runs):
    fl_run(runs, "only_fedavg", "fedavg", 42, 0.5)
    assert client.get("/api/controlled-summary").status_code == 503


def test_no_runs_is_503(runs):
    assert client.get("/api/controlled-summary").status_code == 503
