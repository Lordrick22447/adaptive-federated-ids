"""Check a traffic log with any server's model, then have a second, different model check it again.

First check: the shared (global) model or one site's own model. Second check: a federated random
forest that reads every row independently and either agrees or not. All of them are saved by
f1/run_log_check.py. The uploaded log is read in memory and never stored.
"""

import csv
import io
import json
import math
from functools import lru_cache
from itertools import islice

import artifact_store as store
import detector
import inference
from detector import BENIGN, F1_DIR

RUNS_DIR = F1_DIR / "runs" / "log_check"
MAX_BYTES = 60 * 1024 * 1024
MAX_ROWS = 50_000
MAX_LISTED = 200  # findings returned per kind and server; the counts always cover every row
SAMPLE_ROWS = 2_000
KINDS = ("agreed", "possible-miss", "doubtful")


class LogError(Exception):
    """The uploaded log cannot be read."""


def _run():
    done = sorted(RUNS_DIR.glob("*/report.json"), reverse=True) if RUNS_DIR.is_dir() else []
    if not done:
        raise inference.InferenceUnavailable(
            "The log check models are not on this machine. In the f1 folder, run: "
            ".venv\\Scripts\\python.exe run_log_check.py")
    return done[0].parent


@lru_cache(maxsize=1)
def _load(folder):
    import joblib

    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    files = {k: F1_DIR / report["globalModel"] if k == "global" else folder / f"{k.replace('-', '_')}.pt"
             for k in report["models"]}
    models = {k: inference.load_model(f"log-check:{folder.name}:{k}", str(p))[0] for k, p in files.items()}
    return report, models, joblib.load(folder / "checker.joblib")


def servers():
    """The models to choose from, with how each did on held-out traffic."""
    report, _, _ = _load(_run())
    out = []
    for key, r in report["models"].items():
        tested = {c: v for c, v in r["perClass"].items() if v[1] >= 20}
        weakest = min(tested, key=lambda c: tested[c][0] / tested[c][1])
        out.append({"id": key, **{k: r[k] for k in ("attacks", "attacksFlagged", "benign", "falseAlarms", "macroF1")},
                    "weakest": {"name": weakest, "flagged": tested[weakest][0], "flows": tested[weakest][1]},
                    "secondCheck": r["secondCheck"]})
    return {"servers": out, "testRows": report["testRows"], "checkerAlone": report["checkerAlone"]}


def parse(text):
    """Rows of a CICFlowMeter CSV as (features, labels, line numbers, skipped, truncated)."""
    import numpy as np

    _, _, names = inference.load_preprocessing()
    reader = csv.reader(io.StringIO(text))
    header = []
    for col in next(reader, []):
        col = col.strip().lstrip("\ufeff")
        header.append(f"{col}.1" if col in header else col)  # CICIDS2017 repeats "Fwd Header Length"
    missing = [n for n in names if n not in header]
    if len(missing) == len(names):
        raise LogError("This does not look like a connection log. The models read a CSV with one row per "
                       "connection, made by CICFlowMeter from a network capture. Text logs, such as web "
                       "server or system logs, do not hold the measurements they need.")
    if missing:
        raise LogError(f"The log is missing {len(missing)} of the {len(names)} required columns, "
                       f"for example: {', '.join(missing[:4])}.")
    cols = [header.index(n) for n in names]
    label_col = header.index("Label") if "Label" in header else None
    rows, labels, lines, skipped, truncated = [], [], [], 0, False
    for line, r in enumerate(reader, start=2):
        if not r:
            continue
        if len(rows) >= MAX_ROWS:
            truncated = True
            break
        try:
            values = [float(r[c]) for c in cols]
        except (ValueError, IndexError):
            skipped += 1
            continue
        if not all(map(math.isfinite, values)):
            skipped += 1
            continue
        rows.append(values)
        lines.append(line)
        labels.append((r[label_col].strip() or None) if label_col is not None and label_col < len(r) else None)
    if not rows:
        raise LogError("No usable rows: every row had missing or non-numeric values.")
    return np.array(rows), labels, lines, skipped, truncated


def check(text):
    """Every row through every server's model and through the second checker."""
    import numpy as np
    import torch

    report, models, forests = _load(_run())
    x, labels, lines, skipped, truncated = parse(text)
    _, encoder, names = inference.load_preprocessing()
    classes = np.array([str(c) for c in encoder.classes_])
    benign = int(np.flatnonzero(classes == BENIGN)[0])
    scaled = detector._scale(x)

    votes = np.zeros((len(x), len(classes)))
    for f in forests:
        votes[:, f.classes_] += f.predict_proba(scaled)
    votes /= len(forests)
    score = 1 - votes[:, benign]
    votes[:, benign] = -1
    second_attack = score > report["missLine"]
    second = np.where(second_attack, classes[votes.argmax(1)], BENIGN)

    labelled = all(labels)
    actual = np.array([v or "" for v in labels])
    attack = actual != BENIGN
    pool = {"x": x, "labels": actual, "names": names}
    out = {}
    for key, model in models.items():
        with torch.no_grad():
            conf, idx = torch.softmax(model(torch.from_numpy(scaled)), dim=1).max(dim=1)
        verdicts, conf = classes[idx.numpy()], conf.numpy()
        first = verdicts != BENIGN
        masks = dict(zip(KINDS, (first & second_attack, ~first & second_attack, first & ~second_attack)))
        findings = []
        for kind, mask in masks.items():
            index = np.flatnonzero(mask)
            for i in index[np.argsort(-score[index] if kind != "doubtful" else score[index], kind="stable")][:MAX_LISTED]:
                findings.append({**detector._summary(i, pool, verdicts, conf), "kind": kind, "line": lines[i],
                                 "actual": labels[i], "second": str(second[i]), "secondScore": float(score[i])})
        names_found, n = np.unique(verdicts[first], return_counts=True)
        out[key] = {
            "flagged": int(first.sum()), "counts": {k: int(m.sum()) for k, m in masks.items()},
            "types": dict(zip(names_found.tolist(), n.tolist())), "findings": findings,
            "truth": {
                "attacks": int(attack.sum()), "found": int((first & attack).sum()),
                "recovered": int((masks["possible-miss"] & attack).sum()),
                "missedByBoth": int((~first & ~second_attack & attack).sum()),
                "falseAlarms": int((first & ~attack).sum()),
                "doubtedFalseAlarms": int((masks["doubtful"] & ~attack).sum()),
            } if labelled else None,
        }
    return {"flows": len(x), "skipped": skipped, "truncated": truncated, "listLimit": MAX_LISTED, "servers": out}


@lru_cache(maxsize=1)
def sample():
    """2,000 test rows that come after the 50,000 used for the published scores (else the demo rows)."""
    if not detector.TEST_FILE.is_file():
        return store.path(inference.SAMPLES_FILE).read_text(encoding="utf-8")
    with open(detector.TEST_FILE, encoding="utf-8", newline="") as f:
        return next(f) + "".join(islice(f, detector.POOL_ROWS, detector.POOL_ROWS + SAMPLE_ROWS))
