"""Start a short live Flower simulation (f1/run_fedavg.py) in a separate process and report its status.

Only one live run at a time. Settings are fixed and small so a demo run finishes in about
a minute on CPU. Live runs write to f1/runs/live/, which /api/flower-runs does not list,
so they never mix with the saved controlled experiments. Every status value comes from the
process itself or from files the runner writes (log, test_metrics.csv, status.json).
"""

import csv
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

F1_DIR = Path(os.environ.get("F1_DIR", Path(__file__).resolve().parent.parent / "f1"))
LIVE_DIR = F1_DIR / "runs" / "live"
STRATEGIES = ("fedavg", "quality_aware")
SETTINGS = {
    "rounds": 3,
    "train-fraction": 0.01,
    "max-eval-rows": 1000,
    "max-test-rows": 10000,
    "local-epochs": 1,
    "seed": 42,
}
MAX_RUNTIME_S = 15 * 60

_ANSI = re.compile(r"\x1b\[[0-9;]*m")
_ROUND = re.compile(r"\[ROUND (\d+)/(\d+)\]")
_RUN_OUTPUT = re.compile(r"Run output: (.+)")

_lock = threading.Lock()
_runs = {}        # run_id -> dict(process, log_path, log_file, strategy, started)
_latest = None    # run_id of the most recent run


class LiveRunError(Exception):
    def __init__(self, status_code, message):
        super().__init__(message)
        self.status_code = status_code


def f1_python():
    override = os.environ.get("F1_PYTHON")
    if override:
        return Path(override)
    sub = "Scripts/python.exe" if sys.platform == "win32" else "bin/python"
    return F1_DIR / ".venv" / sub


def _is_running(run):
    return run["process"].poll() is None


def start(strategy):
    """Launch one run; refuses while another live run is still going."""
    global _latest
    if strategy not in STRATEGIES:
        raise LiveRunError(400, f"Unknown strategy '{strategy}'. Options: {list(STRATEGIES)}")
    python = f1_python()
    runner = F1_DIR / "run_fedavg.py"
    if not python.is_file() or not runner.is_file():
        raise LiveRunError(503, "Flower environment not found (expected f1/.venv and f1/run_fedavg.py).")

    with _lock:
        active = next((rid for rid, r in _runs.items() if _is_running(r)), None)
        if active:
            raise LiveRunError(409, f"A live simulation is already running ({active}).")

        LIVE_DIR.mkdir(parents=True, exist_ok=True)
        run_id = f"live-{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:6]}"
        log_path = LIVE_DIR / f"{run_id}.log"
        cmd = [str(python), "run_fedavg.py", "--strategy", strategy, "--runs-dir", str(LIVE_DIR)]
        for key, value in SETTINGS.items():
            cmd += [f"--{key}", str(value)]
        env = {**os.environ, "PYTHONUNBUFFERED": "1"}
        log_file = open(log_path, "w", encoding="utf-8")
        process = subprocess.Popen(cmd, cwd=F1_DIR, stdout=log_file, stderr=subprocess.STDOUT, env=env)
        _runs[run_id] = {
            "process": process, "log_path": log_path, "log_file": log_file,
            "strategy": strategy, "started": time.time(),
        }
        _latest = run_id
    return status(run_id)


def _read_log(path):
    try:
        return _ANSI.sub("", path.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return ""


def _read_rounds(run_dir):
    path = run_dir / "test_metrics.csv" if run_dir else None
    if not path or not path.is_file():
        return []
    try:
        with open(path, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
    except OSError:
        return []
    out = []
    for r in rows:
        try:
            out.append({
                "round": int(r["round"]),
                "testRows": int(r["test-rows"]),
                "loss": float(r["loss"]),
                "accuracy": float(r["accuracy"]),
                "macroF1": float(r["macro_f1"]),
                "weightedF1": float(r["weighted_f1"]),
            })
        except (KeyError, ValueError):
            continue  # partially written row; picked up on the next poll
    return out


def _error_excerpt(log, lines=15):
    tail = [ln for ln in log.splitlines() if ln.strip()][-lines:]
    return "\n".join(tail)


def status(run_id=None):
    run_id = run_id or _latest
    if run_id is None:
        return None
    run = _runs.get(run_id)
    if run is None:
        raise LiveRunError(404, f"Unknown live run: {run_id}")

    process = run["process"]
    elapsed = time.time() - run["started"]
    returncode = process.poll()
    if returncode is None and elapsed > MAX_RUNTIME_S:
        process.kill()
        returncode = process.wait()
        run["timed_out"] = True
    if returncode is not None and not run["log_file"].closed:
        run["log_file"].close()

    log = _read_log(run["log_path"])
    match = _RUN_OUTPUT.search(log)
    run_dir = Path(match.group(1).strip()) if match else None
    rounds = _read_rounds(run_dir)
    completed_rounds = sum(1 for r in rounds if r["round"] >= 1)
    round_markers = _ROUND.findall(log)
    finished_ok = bool(run_dir and (run_dir / "status.json").is_file())

    if returncode is None:
        state = "running"
    elif returncode == 0 and finished_ok:
        state = "completed"
    else:
        state = "failed"

    error = None
    if state == "failed":
        reason = "Stopped after exceeding the time limit." if run.get("timed_out") else (
            f"Process exited with code {returncode}" + ("" if finished_ok else " without writing status.json") + "."
        )
        error = {"message": reason, "logTail": _error_excerpt(log)}

    return {
        "runId": run_id,
        "strategy": run["strategy"],
        "state": state,
        "returncode": returncode,
        "elapsedSeconds": round(elapsed, 1),
        "settings": {"strategy": run["strategy"], "numClients": 5, **SETTINGS},
        "totalRounds": SETTINGS["rounds"],
        "currentRound": int(round_markers[-1][0]) if round_markers else None,
        "completedRounds": completed_rounds,
        "rounds": rounds,
        "runFolder": str(run_dir.relative_to(F1_DIR)) if run_dir and run_dir.is_relative_to(F1_DIR) else None,
        "error": error,
    }
