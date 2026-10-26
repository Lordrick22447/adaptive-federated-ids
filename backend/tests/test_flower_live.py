"""Live simulation endpoints, with the subprocess replaced by a fake (no Ray/Flower launched)."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

import flower_live  # noqa: E402
import main  # noqa: E402

client = TestClient(main.app)


class FakeProcess:
    """Stands in for the runner process; the test drives its log, files and exit code."""

    instances = []

    def __init__(self, cmd, cwd, stdout, stderr, env):
        self.cmd, self.stdout, self.returncode = cmd, stdout, None
        self.run_dir = Path(cmd[cmd.index("--runs-dir") + 1]) / "20260101-000000_x"
        FakeProcess.instances.append(self)

    def poll(self):
        return self.returncode

    def kill(self):
        self.returncode = -9

    def wait(self):
        return self.returncode

    # helpers used by tests
    def log(self, text):
        self.stdout.write(text)
        self.stdout.flush()

    def start_output(self):
        self.run_dir.mkdir(parents=True)
        self.log(f"Run output: {self.run_dir}\n")

    def write_rounds(self, rows):
        lines = ["round,test-rows,loss,accuracy,macro_f1,weighted_f1"]
        lines += [f"{r},10000,1.0,{0.8 + r / 100},{0.3 + r / 100},0.8" for r in rows]
        (self.run_dir / "test_metrics.csv").write_text("\n".join(lines) + "\n")

    def finish(self, ok=True):
        if ok:
            (self.run_dir / "status.json").write_text(json.dumps({"completed": True}))
        self.returncode = 0 if ok else 1


@pytest.fixture(autouse=True)
def fake_env(tmp_path, monkeypatch):
    f1 = tmp_path / "f1"
    (f1 / ".venv").mkdir(parents=True)
    (f1 / "run_fedavg.py").write_text("# stub")
    python = f1 / ".venv" / "python.exe"
    python.write_text("")
    monkeypatch.setattr(flower_live, "F1_DIR", f1)
    monkeypatch.setattr(flower_live, "LIVE_DIR", f1 / "runs" / "live")
    monkeypatch.setenv("F1_PYTHON", str(python))
    monkeypatch.setattr(flower_live.subprocess, "Popen", FakeProcess)
    monkeypatch.setattr(flower_live, "_runs", {})
    monkeypatch.setattr(flower_live, "_latest", None)
    FakeProcess.instances.clear()
    yield
    for run in flower_live._runs.values():
        run["log_file"].close()


def test_start_uses_fixed_safe_settings_and_live_folder():
    res = client.post("/api/flower-live/start", json={"strategy": "quality_aware"})
    assert res.status_code == 202
    body = res.json()
    assert body["state"] == "running" and body["runId"].startswith("live-")
    cmd = FakeProcess.instances[0].cmd
    assert cmd[cmd.index("--strategy") + 1] == "quality_aware"
    assert cmd[cmd.index("--rounds") + 1] == "3"
    assert cmd[cmd.index("--train-fraction") + 1] == "0.01"
    assert Path(cmd[cmd.index("--runs-dir") + 1]) == flower_live.LIVE_DIR
    assert body["totalRounds"] == 3 and body["completedRounds"] == 0 and body["rounds"] == []


@pytest.mark.parametrize("strategy", ["fedprox", "", "../x"])
def test_rejects_unknown_strategy(strategy):
    assert client.post("/api/flower-live/start", json={"strategy": strategy}).status_code == 400
    assert FakeProcess.instances == []


def test_rejects_second_run_while_one_is_running():
    first = client.post("/api/flower-live/start", json={"strategy": "fedavg"})
    second = client.post("/api/flower-live/start", json={"strategy": "fedavg"})
    assert second.status_code == 409
    assert first.json()["runId"] in second.json()["detail"]
    FakeProcess.instances[0].start_output()
    FakeProcess.instances[0].finish()
    assert client.post("/api/flower-live/start", json={"strategy": "fedavg"}).status_code == 202


def test_status_reports_real_round_progress_then_completion():
    run_id = client.post("/api/flower-live/start", json={"strategy": "fedavg"}).json()["runId"]
    proc = FakeProcess.instances[0]
    proc.start_output()
    proc.log("INFO :      [ROUND 1/3]\n")
    proc.write_rounds([0, 1])

    body = client.get(f"/api/flower-live/{run_id}").json()
    assert body["state"] == "running"
    assert body["currentRound"] == 1 and body["completedRounds"] == 1
    assert [r["round"] for r in body["rounds"]] == [0, 1]
    assert body["rounds"][1]["accuracy"] == pytest.approx(0.81)

    proc.log("INFO :      [ROUND 3/3]\n")
    proc.write_rounds([0, 1, 2, 3])
    proc.finish()
    body = client.get(f"/api/flower-live/{run_id}").json()
    assert body["state"] == "completed" and body["completedRounds"] == 3 and body["error"] is None
    assert body["runFolder"].replace("\\", "/").startswith("runs/live/")
    assert client.get("/api/flower-live").json()["run"]["runId"] == run_id


def test_failed_run_reports_exit_code_and_log_tail():
    run_id = client.post("/api/flower-live/start", json={"strategy": "fedavg"}).json()["runId"]
    proc = FakeProcess.instances[0]
    proc.start_output()
    proc.log("\x1b[91mERROR\x1b[0m Failed to register worker to Raylet\n")
    proc.finish(ok=False)
    body = client.get(f"/api/flower-live/{run_id}").json()
    assert body["state"] == "failed"
    assert "exited with code 1" in body["error"]["message"]
    assert "Failed to register worker to Raylet" in body["error"]["logTail"]
    assert "\x1b" not in body["error"]["logTail"]


def test_exit_zero_without_status_json_is_not_completed():
    run_id = client.post("/api/flower-live/start", json={"strategy": "fedavg"}).json()["runId"]
    proc = FakeProcess.instances[0]
    proc.start_output()
    proc.returncode = 0
    assert client.get(f"/api/flower-live/{run_id}").json()["state"] == "failed"


def test_unknown_run_is_404_and_no_runs_is_null():
    assert client.get("/api/flower-live").json()["run"] is None
    assert client.get("/api/flower-live/live-nope").status_code == 404


def test_missing_flower_environment_is_503(monkeypatch, tmp_path):
    monkeypatch.setenv("F1_PYTHON", str(tmp_path / "missing.exe"))
    assert client.post("/api/flower-live/start", json={"strategy": "fedavg"}).status_code == 503
