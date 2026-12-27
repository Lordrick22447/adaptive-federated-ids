import csv
import io
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import detector  # noqa: E402
import log_check  # noqa: E402
from main import app  # noqa: E402

client = TestClient(app)
has_models = any(log_check.RUNS_DIR.glob("*/report.json"))
local_only = pytest.mark.skipif(not (has_models and detector.TEST_FILE.is_file()), reason="needs local f1/data and f1/runs/log_check")


@pytest.fixture(scope="module")
def sample():
    return client.get("/api/log-check/sample").text


def without_labels(text):
    rows = list(csv.reader(io.StringIO(text)))
    k = rows[0].index("Label")
    out = io.StringIO()
    csv.writer(out).writerows(r[:k] + r[k + 1:] for r in rows)
    return out.getvalue()


@local_only
def test_six_servers_are_offered():
    d = client.get("/api/log-check").json()
    assert [s["id"] for s in d["servers"]] == ["global"] + [f"site-{i}" for i in range(1, 6)]


@local_only
def test_backend_reproduces_the_saved_held_out_scores():
    """The served models and checker give the numbers the training script reported."""
    with open(detector.TEST_FILE, encoding="utf-8", newline="") as f:
        text = "".join(line for _, line in zip(range(detector.POOL_ROWS + 1), f))
    d = client.post("/api/log-check", content=text).json()
    assert d["flows"] == detector.POOL_ROWS
    for s in client.get("/api/log-check").json()["servers"]:
        r = d["servers"][s["id"]]
        assert r["truth"]["found"] == s["attacksFlagged"] and r["truth"]["falseAlarms"] == s["falseAlarms"]
        assert r["counts"]["possible-miss"] == s["secondCheck"]["possibleMisses"]
        assert r["truth"]["recovered"] == s["secondCheck"]["realMisses"]


@local_only
def test_sample_counts_add_up(sample):
    d = client.post("/api/log-check", content=sample).json()
    assert d["flows"] == log_check.SAMPLE_ROWS and d["skipped"] == 0
    for r in d["servers"].values():
        t = r["truth"]
        assert t["found"] + t["recovered"] + t["missedByBoth"] == t["attacks"]
        assert r["counts"]["agreed"] + r["counts"]["doubtful"] == r["flagged"] == sum(r["types"].values())
        assert len(r["findings"]) == sum(min(n, d["listLimit"]) for n in r["counts"].values())


@local_only
def test_labels_are_only_used_for_scoring(sample):
    a = client.post("/api/log-check", content=sample).json()["servers"]
    b = client.post("/api/log-check", content=without_labels(sample)).json()["servers"]
    for key in a:
        assert a[key]["counts"] == b[key]["counts"] and b[key]["truth"] is None


@local_only
def test_bad_rows_are_counted(sample):
    lines = sample.splitlines()
    d = client.post("/api/log-check", content="\n".join([*lines[:4], "oops,1", lines[4]])).json()
    assert d["flows"] == 4 and d["skipped"] == 1


def test_other_files_are_refused():
    r = client.post("/api/log-check", content='127.0.0.1 - - "GET / HTTP/1.1" 200\n')
    assert r.status_code == (422 if has_models else 503)
    if has_models:
        assert "does not look like a connection log" in r.json()["detail"]
