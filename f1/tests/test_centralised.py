import csv
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import run_centralised as rc  # noqa: E402
from fedids import task  # noqa: E402

PARTITION_ROWS = {1: 400, 2: 250, 3: 600, 4: 120, 5: 90}


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    _, encoder, names = task.preprocessing()
    labels = list(encoder.classes_[:4])
    rng = np.random.default_rng(0)

    def frame(n):
        df = pd.DataFrame(rng.normal(size=(n, len(names))), columns=names)
        df["Label"] = rng.choice(labels, size=n)
        return df

    d = tmp_path / "data"
    d.mkdir()
    for cid, n in PARTITION_ROWS.items():
        frame(n).to_csv(d / f"client_{cid}_train.csv", index=False)
    frame(300).to_csv(d / "test.csv", index=False)
    (d / "partition_metadata.json").write_text(json.dumps(
        {"client_summary": [{"client": c, "train_rows": n} for c, n in PARTITION_ROWS.items()]}))
    monkeypatch.setattr(task, "DATA_DIR", d)
    return d


def test_pools_exactly_the_rows_each_client_trains_on(data_dir):
    x, y, per_client = rc.pooled_training_rows(5, 0.05)
    expected = {c: math.ceil(n * 0.05) for c, n in PARTITION_ROWS.items()}
    assert per_client == expected
    assert len(y) == sum(expected.values()) == x.shape[0]
    first = task.load_split("client_1_train", expected[1])
    assert np.array_equal(x[: expected[1]].numpy(), first[0].numpy())


def test_run_writes_outputs_and_is_reproducible(data_dir, tmp_path):
    runs = tmp_path / "runs"
    rc.main(["--seeds", "7", "7", "--epochs", "2", "--train-fraction", "0.5",
             "--max-test-rows", "200", "--runs-dir", str(runs)])
    dirs = sorted(runs.iterdir())
    assert len(dirs) == 2  # never reuses a folder, even for the same seed
    for d in dirs:
        assert json.loads((d / "status.json").read_text())["completed"] is True
        cfg = json.loads((d / "config.json").read_text())
        assert cfg["strategy"] == "centralised" and cfg["epochs"] == 2 and cfg["max-test-rows"] == 200
        assert (d / "model.pt").is_file()
    metrics = [list(csv.DictReader(open(d / "test_metrics.csv"))) for d in dirs]
    assert [r["epoch"] for r in metrics[0]] == ["0", "2"]
    assert metrics[0] == metrics[1]  # same seed, same data -> identical results


def test_per_class_file_has_every_encoder_class(data_dir, tmp_path):
    runs = tmp_path / "runs"
    rc.main(["--seeds", "3", "--epochs", "1", "--max-test-rows", "200", "--runs-dir", str(runs)])
    d = next(runs.iterdir())
    rows = list(csv.DictReader(open(d / "test_per_class_final.csv")))
    _, encoder, _ = task.preprocessing()
    assert [r["label"] for r in rows] == list(encoder.classes_)
    saved = list(csv.DictReader(open(d / "test_metrics.csv")))[-1]
    included = [float(r["f1"]) for r in rows if r["in_macro_average"] == "1"]
    assert sum(included) / len(included) == pytest.approx(float(saved["macro_f1"]))


def test_rejects_bad_fraction(data_dir, tmp_path):
    with pytest.raises(SystemExit):
        rc.main(["--train-fraction", "0", "--runs-dir", str(tmp_path / "r")])
